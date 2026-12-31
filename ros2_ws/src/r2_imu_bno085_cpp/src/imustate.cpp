// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
#include "r2_imu_bno085_cpp/imustate.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>

namespace r2imu
{

namespace
{
template<typename Q>
void trim(Q & q, double now)
{
  while (!q.empty() && std::get<0>(q.front()) <= now - WINDOW) {
    q.pop_front();
  }
}

// json.dumps of a str (ensure_ascii): quotes, backslashes and control characters escaped, anything
// beyond ASCII as \uXXXX (UTF-16, as Python)
std::string json_str(const std::string & s)
{
  std::string out = "\"";
  char buf[16];
  for (size_t i = 0; i < s.size(); ) {
    unsigned char c = s[i];
    unsigned cp = c;
    size_t n = 1;
    if (c >= 0x80) {
      if ((c & 0xE0) == 0xC0 && i + 1 < s.size()) {
        cp = ((c & 0x1F) << 6) | (s[i + 1] & 0x3F);
        n = 2;
      } else if ((c & 0xF0) == 0xE0 && i + 2 < s.size()) {
        cp = ((c & 0x0F) << 12) | ((s[i + 1] & 0x3F) << 6) | (s[i + 2] & 0x3F);
        n = 3;
      } else if ((c & 0xF8) == 0xF0 && i + 3 < s.size()) {
        cp = ((c & 0x07) << 18) | ((s[i + 1] & 0x3F) << 12) | ((s[i + 2] & 0x3F) << 6) | (s[i + 3] & 0x3F);
        n = 4;
      }
    }
    i += n;
    switch (cp) {
      case '"': out += "\\\""; continue;
      case '\\': out += "\\\\"; continue;
      case '\n': out += "\\n"; continue;
      case '\r': out += "\\r"; continue;
      case '\t': out += "\\t"; continue;
      case '\b': out += "\\b"; continue;
      case '\f': out += "\\f"; continue;
      default: break;
    }
    if (cp < 0x20 || (cp >= 0x7F && cp < 0x10000)) {
      std::snprintf(buf, sizeof(buf), "\\u%04x", cp);
      out += buf;
    } else if (cp >= 0x10000) {
      unsigned v = cp - 0x10000;
      std::snprintf(buf, sizeof(buf), "\\u%04x\\u%04x", 0xD800 + (v >> 10), 0xDC00 + (v & 0x3FF));
      out += buf;
    } else {
      out += static_cast<char>(cp);
    }
  }
  return out + "\"";
}

std::string json_bool(bool b) {return b ? "true" : "false";}

std::string json_opt(const std::optional<double> & v)
{
  return v ? py_float(py_round(*v, 2)) : "null";
}
}  // namespace

std::array<double, 3> Stats::frame(double t, double r2_pitch, double r2_roll, std::array<double, 3> accel_r2)
{
  auto lin = linear_accel(r2_pitch, r2_roll, accel_r2);
  frames_.emplace_back(t, std::sqrt(py_sum({lin[0] * lin[0], lin[1] * lin[1], lin[2] * lin[2]})));
  trim(frames_, t);
  return lin;
}

void Stats::raw(double t, double roll, double pitch)
{
  raw_.emplace_back(t, roll, pitch);
  trim(raw_, t);
}

int Stats::fps(double now)
{
  trim(frames_, now);
  return static_cast<int>(frames_.size());
}

double Stats::bump(double now)
{
  trim(frames_, now);
  double m = 0.0;
  bool any = false;
  for (auto & f : frames_) {
    m = any ? std::max(m, f.second) : f.second;
    any = true;
  }
  return m;
}

std::vector<std::pair<double, double>> Stats::last_second(double now)
{
  trim(raw_, now);
  std::vector<std::pair<double, double>> out;
  for (auto & r : raw_) {
    out.emplace_back(std::get<1>(r), std::get<2>(r));
  }
  return out;
}

Impact::Impact(double threshold, double hold_s)
: threshold_(threshold), hold_s_(hold_s) {}

std::optional<double> Impact::step(double t, std::array<double, 3> a)
{
  if (!base_) {
    base_ = std::array<double, 2>{a[0], a[1]};
    t_ = t;
    return std::nullopt;
  }
  double dx = a[0] - (*base_)[0], dy = a[1] - (*base_)[1];
  double k = std::min(1.0, std::max(0.0, t - t_) / BASE_S);
  t_ = t;
  double h = std::hypot(dx, dy);
  bool fresh = threshold_ > 0 && h >= threshold_ && (!last_ || t - *last_ >= hold_s_);
  (*base_)[0] += k * dx;            // what R2 feels follows, a lasting change included
  (*base_)[1] += k * dy;
  if (!fresh) {
    return std::nullopt;
  }
  last_ = t;
  return h;
}

std::string status_json(const StatusIn & s)
{
  std::string level = "null";
  if (s.cfg.level) {
    level = "{\"roll_deg\": " + py_float(s.cfg.level->roll_deg) + ", \"pitch_deg\": " +
      py_float(s.cfg.level->pitch_deg) + "}";
  }
  return "{\"connected\": " + json_bool(s.connected) +
         ", \"port\": " + json_str(s.port) +
         ", \"fps\": " + std::to_string(s.fps) +
         ", \"bad_frames\": " + std::to_string(s.bad_frames) +
         ", \"levelled\": " + json_bool(s.cfg.level.has_value()) +
         ", \"level\": " + level +
         ", \"box\": " + json_str(s.cfg.box) +
         ", \"front\": " + json_str(s.cfg.front) +
         ", \"in_use\": " + json_bool(s.cfg.in_use) +
         ", \"invert_yaw\": " + json_bool(s.cfg.invert_yaw) +
         ", \"last_frame_age\": " + json_opt(s.last_frame_age) +
         ", \"bump\": " + json_opt(s.bump) +
         ", \"simulate\": " + json_bool(s.simulate) +
         ", \"error\": " + json_str(s.error) + "}";
}

Sample sim_sample(double t, int index)
{
  double pitch = 6.0 * std::sin(t * 0.7), roll = 12.0 * std::sin(t * 0.45);   // the chip's: about X and about Y
  double yaw = py_mod(12.0 * t + 180.0, 360.0) - 180.0;
  const double deg = M_PI / 180.0, g = 9.80665;
  const double cp = std::cos(pitch * deg), sp = std::sin(pitch * deg);
  const double cr = std::cos(roll * deg), sr = std::sin(roll * deg);
  const double still[3] = {-g * cp * sr, g * sp, g * cp * cr};   // gravity as felt at that tilt
  double push[3] = {1.2 * std::sin(t * 1.3), 0.8 * std::sin(t * 0.9 + 1.0), 0.3 * std::sin(t * 2.1)};
  Sample s;
  s.index = index & 0xFF;
  s.yaw = yaw;
  s.pitch = pitch;
  s.roll = roll;
  for (int k = 0; k < 3; ++k) {
    s.accel[k] = still[k] + push[k];
  }
  return s;
}

int publish_every(double rate_hz, double publish_hz)
{
  if (publish_hz <= 0) {
    return 1;
  }
  return std::max(1, static_cast<int>(py_round(rate_hz / publish_hz, 0)));
}

}  // namespace r2imu
