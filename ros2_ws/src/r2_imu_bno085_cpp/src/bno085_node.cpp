// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The BNO085 IMU node in C++: the same topics, services, parameters and settings file as
// r2_imu_bno085/bno085_node.py, for less CPU on the Pi 4. Launch it with imu_impl:=cpp.
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <mutex>
#include <optional>
#include <string>
#include <vector>

#include <geometry_msgs/msg/transform_stamped.hpp>
#include <rclcpp/rclcpp.hpp>
#include <sensor_msgs/msg/imu.hpp>
#include <std_msgs/msg/float32.hpp>
#include <std_msgs/msg/string.hpp>
#include <std_srvs/srv/trigger.hpp>
#include <tf2_msgs/msg/tf_message.hpp>

#include "r2_imu_bno085_cpp/calib.hpp"
#include "r2_imu_bno085_cpp/imustate.hpp"
#include "r2_imu_bno085_cpp/rvc.hpp"
#include "serial_reader.hpp"

using namespace std::chrono_literals;
using Trigger = std_srvs::srv::Trigger;

namespace r2imu
{

namespace
{
// Rough noise, as variances for the message (to tune on the droid), as in the Python node
constexpr double ORIENT_VAR = 0.01 * 0.01;
constexpr double RATE_VAR = 0.02 * 0.02;
constexpr double ACCEL_VAR = 0.05 * 0.05;
constexpr double TILT_EVERY = 0.1;
const char * LIVE[] = {"in_use", "port", "box", "front", "invert_yaw"};

double mono()
{
  return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

double wrap(double d) {return py_mod(d + 180.0, 360.0) - 180.0;}

std::string expand_user(const std::string & p)
{
  if (p.rfind("~", 0) == 0) {
    const char * home = std::getenv("HOME");
    return std::string(home ? home : "") + p.substr(1);
  }
  return p;
}

std::string fmt(const char * f, double v)
{
  char buf[64];
  std::snprintf(buf, sizeof(buf), f, v);
  return buf;
}
}  // namespace

class Bno085Node : public rclcpp::Node
{
public:
  Bno085Node()
  : Node("imu")
  {
    auto d = [this](const std::string & n, auto v, const std::string & what = "") {
        rcl_interfaces::msg::ParameterDescriptor desc;
        desc.description = what;
        return declare_parameter(n, v, desc);
      };
    d("port", std::string("/dev/ttyAMA3"), "The Pi UART the BNO085's SDA (its TX) goes to");
    int baud = d("baud", 115200);
    rate_hz_ = d("rate_hz", 100.0, "Frames a second the BNO085 sends in RVC mode");
    double publish_hz = d("publish_hz", 50.0, "/imu/data a second (a divisor of rate_hz: 50 = every other frame)");
    frame_id_ = d("frame_id", std::string("imu_link"));
    double x = d("x", 0.0, "Where the board sits on R2 (base_link, metres): x");
    double y = d("y", 0.0, "Where the board sits on R2 (base_link, metres): y");
    double z = d("z", 0.30, "Where the board sits on R2 (base_link, metres): z");
    zero_yaw_ = d("zero_yaw", true, "Heading 0 = where R2 points when the node starts");
    d("invert_yaw", false, "If turning left makes heading go down");
    d("in_use", true, "false: read and report, but publish no /imu/data");
    d("box", std::string("standing"), "standing (board on the floor) or lying (on the divider)");
    d("front", std::string("+x"), "Which of the board's arrows points to R2's front: +x -x +y -y");
    simulate_ = d("simulate", false, "No board: a pretend IMU, to try the console");
    user_file_ = expand_user(d("user_file", std::string("~/.config/ros2d2/imu.yaml")));
    tilt_warn_ = d("tilt_warn_deg", 20.0);
    impact_ = std::make_unique<Impact>(d("impact_ms2", 9.0,
      "A knock ahead/back or sideways above this (m/s², no gravity) is an impact: 0 = off"));
    stale_sec_ = d("stale_sec", 0.5, "No frame this long = warn");
    double reconnect_sec = d("reconnect_sec", 5.0);
    publish_every_ = publish_every(rate_hz_, publish_hz);

    // the user's file wins: load it, and put its values in the parameters before anyone can change them
    std::tie(cfg_, file_error_) = load_user(user_file_);
    if (!file_error_.empty()) {
      RCLCPP_WARN(get_logger(), "%s", file_error_.c_str());
    }
    set_parameters({rclcpp::Parameter("in_use", cfg_.in_use), rclcpp::Parameter("port", cfg_.port),
        rclcpp::Parameter("box", cfg_.box), rclcpp::Parameter("front", cfg_.front),
        rclcpp::Parameter("invert_yaw", cfg_.invert_yaw)});
    mount_ = std::make_unique<Mount>(cfg_.level, cfg_.front);
    param_cb_ = add_on_set_parameters_callback([this](const std::vector<rclcpp::Parameter> & p) {
          return on_params(p);
        });

    pub_imu_ = create_publisher<sensor_msgs::msg::Imu>("/imu/data", 10);
    pub_tilt_ = create_publisher<std_msgs::msg::Float32>("/imu/tilt", 10);
    pub_impact_ = create_publisher<std_msgs::msg::Float32>("/imu/impact", 10);
    pub_status_ = create_publisher<std_msgs::msg::String>("/imu/status", 10);
    publish_tf(x, y, z);
    srv_level_ = create_service<Trigger>("/imu/level_here",
        [this](const std::shared_ptr<Trigger::Request>, std::shared_ptr<Trigger::Response> r) {level_here(*r);});
    srv_zero_ = create_service<Trigger>("/imu/heading_zero",
        [this](const std::shared_ptr<Trigger::Request>, std::shared_ptr<Trigger::Response> r) {heading_zero(*r);});
    srv_forget_ = create_service<Trigger>("/imu/forget_calibration",
        [this](const std::shared_ptr<Trigger::Request>, std::shared_ptr<Trigger::Response> r) {forget(*r);});

    // the message, built once with its fixed covariances and refilled for every frame
    for (int i = 0; i < 3; ++i) {
      imu_msg_.orientation_covariance[i * 4] = ORIENT_VAR;
      imu_msg_.angular_velocity_covariance[i * 4] = RATE_VAR;
      imu_msg_.linear_acceleration_covariance[i * 4] = ACCEL_VAR;
    }

    if (simulate_) {
      sim_t0_ = mono();
      sim_timer_ = create_wall_timer(10ms, [this] {sim_tick();});
      RCLCPP_INFO(get_logger(), "simulate: a pretend BNO085, no board needed");
    } else {
      reader_ = std::make_unique<SerialReader>(cfg_.port, baud, reconnect_sec,
          [this](const uint8_t * b, size_t n) {on_bytes(b, n);},
          [this, baud, reconnect_sec](bool ok, const std::string & why) {
            std::lock_guard<std::recursive_mutex> g(lock_);
            if (ok) {
              parser_ = RvcParser();
              prev_.reset();
              yaw0_.reset();
              last_at_ = mono();
              RCLCPP_INFO(get_logger(), "listening for the BNO085 on %s at %d baud", cfg_.port.c_str(), baud);
            } else {
              RCLCPP_WARN_THROTTLE(get_logger(), *get_clock(), 60000, "cannot open %s (%s); retrying every %s s",
                cfg_.port.c_str(), why.c_str(), py_float(reconnect_sec).c_str());
            }
          },
          [this](const std::string & why) {
            std::lock_guard<std::recursive_mutex> g(lock_);
            RCLCPP_ERROR(get_logger(), "lost %s: %s", cfg_.port.c_str(), why.c_str());
          });
      reader_->start();
    }
    status_timer_ = create_wall_timer(500ms, [this] {status();});
  }

  ~Bno085Node() override {stop();}

  /** Stop reading before the context goes (Ctrl-C): no publishing into a dead context. */
  void stop()
  {
    if (reader_) {
      reader_->stop();
    }
  }

private:
  void publish_tf(double x, double y, double z)
  {
    auto latched = rclcpp::QoS(1).transient_local().reliable();
    pub_tf_ = create_publisher<tf2_msgs::msg::TFMessage>("/tf_static", latched);
    geometry_msgs::msg::TransformStamped t;
    t.header.stamp = now();
    t.header.frame_id = "base_link";
    t.child_frame_id = frame_id_;
    t.transform.translation.x = x;
    t.transform.translation.y = y;
    t.transform.translation.z = z;
    t.transform.rotation.w = 1.0;
    tf2_msgs::msg::TFMessage m;
    m.transforms.push_back(t);
    pub_tf_->publish(m);
  }

  // ---- settings: checked, applied and saved ----
  rcl_interfaces::msg::SetParametersResult on_params(const std::vector<rclcpp::Parameter> & params)
  {
    rcl_interfaces::msg::SetParametersResult res;
    res.successful = true;
    Config next;
    bool any = false;
    {
      std::lock_guard<std::recursive_mutex> g(lock_);
      next = cfg_;
    }
    for (const auto & p : params) {
      std::string n = p.get_name();
      bool live = false;
      for (const char * l : LIVE) {
        live = live || n == l;
      }
      if (!live) {
        continue;
      }
      std::string why;
      if (n == "in_use" || n == "invert_yaw") {
        if (p.get_type() != rclcpp::ParameterType::PARAMETER_BOOL) {
          why = n + " must be true or false";
        }
      } else if (p.get_type() != rclcpp::ParameterType::PARAMETER_STRING) {
        why = check_setting(n, YAML::Node());          // the message for a wrong type
      } else {
        YAML::Node v(p.as_string());
        v.SetTag("!");                                  // a string, whatever it looks like
        why = check_setting(n, v);
      }
      if (!why.empty()) {
        res.successful = false;
        res.reason = why;
        return res;
      }
      any = true;
      if (n == "in_use") {next.in_use = p.as_bool();}
      if (n == "invert_yaw") {next.invert_yaw = p.as_bool();}
      if (n == "port") {next.port = p.as_string();}
      if (n == "box") {next.box = p.as_string();}
      if (n == "front") {next.front = p.as_string();}
    }
    if (!any) {
      return res;
    }
    std::lock_guard<std::recursive_mutex> g(lock_);
    if (!save_user(user_file_, next)) {
      res.successful = false;
      res.reason = "cannot save " + user_file_;
      return res;
    }
    bool port_changed = next.port != cfg_.port;
    bool front_changed = next.front != cfg_.front;
    cfg_ = next;
    file_error_.clear();
    if (front_changed) {
      new_mount();
    }
    if (port_changed && reader_) {
      reader_->set_port(cfg_.port);                     // the reader opens the new port
    }
    return res;
  }

  /** A new levelling or front: keep the heading where it was, and start the rates afresh. */
  void new_mount()
  {
    auto fresh = std::make_unique<Mount>(cfg_.level, cfg_.front);
    if (last_chip_ && yaw0_) {
      const Sample & c = *last_chip_;
      *yaw0_ += wrap(fresh->to_r2(c.yaw, c.pitch, c.roll)[0] - mount_->to_r2(c.yaw, c.pitch, c.roll)[0]);
    }
    mount_ = std::move(fresh);
    prev_.reset();
  }

  // ---- services ----
  void level_here(Trigger::Response & r)
  {
    std::lock_guard<std::recursive_mutex> g(lock_);
    auto [lv, why] = level_from(stats_.last_second(mono()));
    if (!lv) {
      r.success = false;
      r.message = why;
      return;
    }
    Config next = cfg_;
    next.level = lv;
    if (!save_user(user_file_, next)) {
      r.success = false;
      r.message = "cannot save " + user_file_;
      return;
    }
    cfg_.level = lv;
    new_mount();
    r.success = true;
    r.message = "Levelled: roll " + fmt("%.1f", lv->roll_deg) + "°, pitch " + fmt("%.1f", lv->pitch_deg) +
      "° are now 0";
  }

  void heading_zero(Trigger::Response & r)
  {
    std::lock_guard<std::recursive_mutex> g(lock_);
    if (!last_r2_yaw_) {
      r.success = false;
      r.message = "no frames from the IMU (is it connected?)";
      return;
    }
    yaw0_ = last_r2_yaw_;
    r.success = true;
    r.message = "Heading 0 is where R2 points now (until the node restarts)";
  }

  void forget(Trigger::Response & r)
  {
    std::lock_guard<std::recursive_mutex> g(lock_);
    Config next = cfg_;
    next.level.reset();
    if (!save_user(user_file_, next)) {
      r.success = false;
      r.message = "cannot save " + user_file_;
      return;
    }
    cfg_.level.reset();
    new_mount();
    r.success = true;
    r.message = "Calibration forgotten";
  }

  // ---- the board ----
  void on_bytes(const uint8_t * b, size_t n)
  {
    if (!rclcpp::ok()) {
      return;
    }
    double t = mono();
    std::lock_guard<std::recursive_mutex> g(lock_);
    try {
      for (const auto & s : parser_.feed(b, n)) {
        last_at_ = t;
        publish(s, t);
      }
    } catch (const std::exception & e) {
      if (rclcpp::ok()) {
        throw;
      }
      return;                                           // shutting down mid-publish
    }
    if (parser_.bad_frames() > bad_logged_) {
      RCLCPP_WARN_THROTTLE(get_logger(), *get_clock(), 10000,
        "%d frames with a wrong checksum so far (baud rate or wiring?)", parser_.bad_frames());
      bad_logged_ = parser_.bad_frames();
    }
  }

  void sim_tick()
  {
    double t = mono();
    std::lock_guard<std::recursive_mutex> g(lock_);
    last_at_ = t;
    publish(sim_sample(t - sim_t0_, sim_i_), t);
    ++sim_i_;
  }

  void publish(const Sample & s, double t)
  {
    stats_.raw(t, s.roll, s.pitch);
    last_chip_ = s;
    auto r2 = mount_->to_r2(s.yaw, s.pitch, s.roll);
    double y = r2[0], pitch = r2[1], roll = r2[2];
    last_r2_yaw_ = y;
    if (!yaw0_) {
      yaw0_ = zero_yaw_ ? y : 0.0;
    }
    double sign = cfg_.invert_yaw ? -1.0 : 1.0;
    double yaw = sign * wrap(y - *yaw0_);
    auto accel = mount_->vec(s.accel);
    stats_.frame(t, pitch, roll, accel);
    if (cfg_.in_use && !simulate_) {
      auto knock = impact_->step(t, accel);        // gravity in: Impact compares with the last 0.5 s
      if (knock) {
        std_msgs::msg::Float32 m;
        m.data = static_cast<float>(*knock);
        pub_impact_->publish(m);
        RCLCPP_WARN(get_logger(), "impact: %.1f m/s² sideways/ahead: R2 hit something", *knock);
      }
    }

    auto & rate = imu_msg_.angular_velocity;
    if (prev_) {
      // time between frames from their index (one per frame), not from when they arrived
      double dt = py_mod(s.index - (*prev_)[0], 256.0) / rate_hz_;
      rate.x = yaw_rate((*prev_)[3], roll, dt);
      rate.y = yaw_rate((*prev_)[2], pitch, dt);
      rate.z = sign * yaw_rate((*prev_)[1], y, dt);
    } else {
      rate.x = rate.y = rate.z = 0.0;
    }
    prev_ = std::array<double, 4>{static_cast<double>(s.index), y, pitch, roll};
    if (!cfg_.in_use) {
      return;
    }

    ++frame_n_;
    if (frame_n_ % publish_every_ == 0) {
      imu_msg_.header.stamp = now();
      imu_msg_.header.frame_id = frame_id_;
      auto q = quaternion(yaw, pitch, roll);
      imu_msg_.orientation.x = q[0];
      imu_msg_.orientation.y = q[1];
      imu_msg_.orientation.z = q[2];
      imu_msg_.orientation.w = q[3];
      imu_msg_.linear_acceleration.x = accel[0];
      imu_msg_.linear_acceleration.y = accel[1];
      imu_msg_.linear_acceleration.z = accel[2];
      pub_imu_->publish(imu_msg_);
    }

    if (t - tilt_at_ < TILT_EVERY) {
      return;
    }
    tilt_at_ = t;
    std_msgs::msg::Float32 m;
    m.data = static_cast<float>(tilt_deg(pitch, roll));
    pub_tilt_->publish(m);
    if (m.data > tilt_warn_) {
      RCLCPP_WARN_THROTTLE(get_logger(), *get_clock(), 2000, "tilted %.0f degrees", m.data);
    }
  }

  void status()
  {
    double t = mono();
    StatusIn s;
    bool reading;
    std::optional<double> age;
    {
      std::lock_guard<std::recursive_mutex> g(lock_);
      if (last_at_) {
        age = t - *last_at_;
      }
      reading = simulate_ || (reader_ && reader_->connected());
      s.connected = age && *age <= stale_sec_ && reading;
      s.port = simulate_ ? "simulated" : cfg_.port;
      s.fps = stats_.fps(t);
      s.bad_frames = parser_.bad_frames();
      s.cfg = cfg_;
      s.last_frame_age = age;
      s.bump = stats_.bump(t);
      s.simulate = simulate_;
      s.error = file_error_;
    }
    if (reading && !simulate_ && age && *age > stale_sec_) {
      RCLCPP_WARN_THROTTLE(get_logger(), *get_clock(), 10000,
        "no BNO085 frames for %.1f s (P0 to 3V3 for RVC mode? SDA to the Pi's RX?)", *age);
    }
    std_msgs::msg::String m;
    m.data = status_json(s);
    pub_status_->publish(m);
  }

  // read once at start (the live settings are in cfg_)
  double rate_hz_ = 100.0, tilt_warn_ = 20.0, stale_sec_ = 0.5;
  int publish_every_ = 2;
  std::string frame_id_, user_file_;
  bool zero_yaw_ = true, simulate_ = false;

  // shared by the reader thread and the executor
  std::recursive_mutex lock_;
  Config cfg_;
  std::string file_error_;
  std::unique_ptr<Mount> mount_;
  std::unique_ptr<Impact> impact_;
  RvcParser parser_;
  Stats stats_;
  std::optional<std::array<double, 4>> prev_;   // (index, yaw, pitch, roll) of R2, for the rates
  std::optional<Sample> last_chip_;
  std::optional<double> last_r2_yaw_, yaw0_, last_at_;
  double tilt_at_ = 0.0;
  long frame_n_ = 0;
  int bad_logged_ = 0;
  double sim_t0_ = 0.0;
  int sim_i_ = 0;
  sensor_msgs::msg::Imu imu_msg_;

  std::unique_ptr<SerialReader> reader_;
  rclcpp::Publisher<sensor_msgs::msg::Imu>::SharedPtr pub_imu_;
  rclcpp::Publisher<std_msgs::msg::Float32>::SharedPtr pub_tilt_, pub_impact_;
  rclcpp::Publisher<std_msgs::msg::String>::SharedPtr pub_status_;
  rclcpp::Publisher<tf2_msgs::msg::TFMessage>::SharedPtr pub_tf_;
  rclcpp::Service<Trigger>::SharedPtr srv_level_, srv_zero_, srv_forget_;
  rclcpp::TimerBase::SharedPtr sim_timer_, status_timer_;
  rclcpp::node_interfaces::OnSetParametersCallbackHandle::SharedPtr param_cb_;
};

}  // namespace r2imu

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<r2imu::Bno085Node>();
  rclcpp::on_shutdown([node] {node->stop();});
  rclcpp::spin(node);
  node->stop();
  rclcpp::shutdown();
  return 0;
}
