// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
#include "r2_imu_bno085_cpp/calib.hpp"

#include <unistd.h>

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <regex>
#include <sstream>

#include "r2_imu_bno085_cpp/rvc.hpp"

namespace r2imu
{

namespace
{
using M3 = std::array<std::array<double, 3>, 3>;
constexpr double DEG = M_PI / 180.0;
const char * BOXES[] = {"standing", "lying"};
const char * FRONTS[] = {"+x", "-x", "+y", "-y"};

std::array<double, 3> front_arrow(const std::string & f)
{
  if (f == "-x") {return {-1.0, 0.0, 0.0};}
  if (f == "+y") {return {0.0, 1.0, 0.0};}
  if (f == "-y") {return {0.0, -1.0, 0.0};}
  return {1.0, 0.0, 0.0};
}

M3 rx(double a)
{
  double c = std::cos(a * DEG), s = std::sin(a * DEG);
  return {{{1, 0, 0}, {0, c, -s}, {0, s, c}}};
}

M3 ry(double a)
{
  double c = std::cos(a * DEG), s = std::sin(a * DEG);
  return {{{c, 0, s}, {0, 1, 0}, {-s, 0, c}}};
}

M3 rz(double a)
{
  double c = std::cos(a * DEG), s = std::sin(a * DEG);
  return {{{c, -s, 0}, {s, c, 0}, {0, 0, 1}}};
}

M3 mul(const M3 & a, const M3 & b)
{
  M3 r{};
  for (int i = 0; i < 3; ++i) {
    for (int j = 0; j < 3; ++j) {
      r[i][j] = a[i][0] * b[0][j] + a[i][1] * b[1][j] + a[i][2] * b[2][j];
    }
  }
  return r;
}

std::array<double, 3> mat_apply(const M3 & m, const std::array<double, 3> & v)
{
  std::array<double, 3> r{};
  for (int i = 0; i < 3; ++i) {
    r[i] = m[i][0] * v[0] + m[i][1] * v[1] + m[i][2] * v[2];
  }
  return r;
}

double wrap(double d) {return py_mod(d + 180.0, 360.0) - 180.0;}

double circular_mean(const std::vector<double> & xs)
{
  std::vector<double> s, c;
  for (double x : xs) {
    s.push_back(std::sin(x * DEG));
    c.push_back(std::cos(x * DEG));
  }
  return std::atan2(py_sum(s), py_sum(c)) / DEG;
}

std::string str_strip(const std::string & s)
{
  const char * ws = " \t\n\r\f\v";
  auto a = s.find_first_not_of(ws);
  if (a == std::string::npos) {
    return "";
  }
  return s.substr(a, s.find_last_not_of(ws) - a + 1);
}

// What PyYAML (YAML 1.1) makes of a node: the type the Python code then checks
enum class Kind { Null, Bool, Int, Float, Str, Map, Seq };

const std::regex & re_bool()
{
  static const std::regex r("yes|Yes|YES|no|No|NO|true|True|TRUE|false|False|FALSE|on|On|ON|off|Off|OFF");
  return r;
}
const std::regex & re_int()
{
  static const std::regex r(
    "[-+]?0b[0-1_]+|[-+]?0[0-7_]+|[-+]?(?:0|[1-9][0-9_]*)|[-+]?0x[0-9a-fA-F_]+|[-+]?[1-9][0-9_]*(?::[0-5]?[0-9])+");
  return r;
}
const std::regex & re_float()
{
  static const std::regex r(
    "[-+]?(?:[0-9][0-9_]*)\\.[0-9_]*(?:[eE][-+][0-9]+)?|\\.[0-9_]+(?:[eE][-+][0-9]+)?"
    "|[-+]?[0-9][0-9_]*(?::[0-5]?[0-9])+\\.[0-9_]*|[-+]?\\.(?:inf|Inf|INF)|\\.(?:nan|NaN|NAN)");
  return r;
}
const std::regex & re_null()
{
  static const std::regex r("~|null|Null|NULL|");
  return r;
}

Kind kind_of(const YAML::Node & n)
{
  if (!n.IsDefined() || n.IsNull()) {
    return Kind::Null;
  }
  if (n.IsMap()) {return Kind::Map;}
  if (n.IsSequence()) {return Kind::Seq;}
  if (n.Tag() == "!") {          // quoted: always a string
    return Kind::Str;
  }
  const std::string & s = n.Scalar();
  if (std::regex_match(s, re_null())) {return Kind::Null;}
  if (std::regex_match(s, re_bool())) {return Kind::Bool;}
  if (std::regex_match(s, re_int())) {return Kind::Int;}
  if (std::regex_match(s, re_float())) {return Kind::Float;}
  return Kind::Str;
}

bool as_bool(const YAML::Node & n)
{
  std::string s = n.Scalar();
  std::transform(s.begin(), s.end(), s.begin(), ::tolower);
  return s == "yes" || s == "true" || s == "on";
}

bool is_number(const YAML::Node & n)
{
  Kind k = kind_of(n);
  return k == Kind::Int || k == Kind::Float;
}

// a string PyYAML writes plain (unquoted); else it single-quotes it
bool plain_ok(const std::string & s)
{
  if (s.empty() || s != str_strip(s)) {
    return false;
  }
  static const std::regex safe("[A-Za-z0-9/_.+=~-][A-Za-z0-9/_. +=~-]*");
  if (!std::regex_match(s, safe)) {
    return false;
  }
  if (s == "-" || s.rfind("- ", 0) == 0 || s.find(" #") != std::string::npos) {
    return false;
  }
  YAML::Node n = YAML::Load(s);
  return kind_of(n) == Kind::Str;
}

std::string yaml_str(const std::string & s)
{
  if (plain_ok(s)) {
    return s;
  }
  std::string out = "'";
  for (char c : s) {
    out += c;
    if (c == '\'') {
      out += '\'';
    }
  }
  return out + "'";
}
}  // namespace

Mount::Mount(std::optional<Level> level, const std::string & front)
{
  M3 lv = level ? mul(rx(level->pitch_deg), ry(level->roll_deg)) : rz(0.0);
  // the printed arrow, once levelled, lies flat: turn round R2's vertical until it points forward
  auto a = mat_apply(lv, front_arrow(front));
  m_ = mul(rz(-(std::atan2(a[1], a[0]) / DEG)), lv);
  for (int i = 0; i < 3; ++i) {
    for (int j = 0; j < 3; ++j) {
      mt_[i][j] = m_[j][i];
    }
  }
}

std::array<double, 3> Mount::to_r2(double yaw, double pitch, double roll) const
{
  double cy = std::cos(yaw * DEG), sy = std::sin(yaw * DEG);
  double cp = std::cos(pitch * DEG), sp = std::sin(pitch * DEG);
  double cr = std::cos(roll * DEG), sr = std::sin(roll * DEG);
  // the chip's attitude, Rz(yaw)·Rx(pitch)·Ry(roll): in RVC its pitch is about X and its roll about Y
  double r0[3] = {cy * cr - sy * sp * sr, -sy * cp, cy * sr + sy * sp * cr};
  double r1[3] = {sy * cr + cy * sp * sr, cy * cp, sy * sr - cy * sp * cr};
  double r2[3] = {-cp * sr, sp, cp * cr};
  const auto & mt = mt_;
  double c0[3] = {mt[0][0], mt[1][0], mt[2][0]};
  double a00 = r0[0] * c0[0] + r0[1] * c0[1] + r0[2] * c0[2];
  double a10 = r1[0] * c0[0] + r1[1] * c0[1] + r1[2] * c0[2];
  double a20 = r2[0] * c0[0] + r2[1] * c0[1] + r2[2] * c0[2];
  double a21 = r2[0] * mt[0][1] + r2[1] * mt[1][1] + r2[2] * mt[2][1];
  double a22 = r2[0] * mt[0][2] + r2[1] * mt[1][2] + r2[2] * mt[2][2];
  return {std::atan2(a10, a00) / DEG, std::asin(std::max(-1.0, std::min(1.0, -a20))) / DEG,
    std::atan2(a21, a22) / DEG};
}

std::array<double, 3> Mount::vec(std::array<double, 3> v) const {return mat_apply(m_, v);}

std::array<double, 3> linear_accel(double pitch, double roll, std::array<double, 3> a)
{
  double cp = std::cos(pitch * DEG), sp = std::sin(pitch * DEG);
  double cr = std::cos(roll * DEG), sr = std::sin(roll * DEG);
  return {a[0] + G * sp, a[1] - G * cp * sr, a[2] - G * cp * cr};
}

std::pair<std::optional<Level>, std::string> level_from(const std::vector<std::pair<double, double>> & s)
{
  if (s.size() < LEVEL_MIN_SAMPLES) {
    return {std::nullopt, "no frames from the IMU (is it connected?)"};
  }
  std::vector<double> rolls, pitches;
  for (auto & rp : s) {
    rolls.push_back(rp.first);
    pitches.push_back(rp.second);
  }
  double roll = circular_mean(rolls), pitch = circular_mean(pitches);
  double spread = 0.0;
  for (auto & rp : s) {
    spread = std::max(spread, std::max(std::abs(wrap(rp.first - roll)), std::abs(wrap(rp.second - pitch))));
  }
  if (spread > LEVEL_STILL_DEG) {
    char buf[64];
    std::snprintf(buf, sizeof(buf), "%.1f", spread);
    return {std::nullopt, std::string("R2 moved ") + buf + "° in the last second: nothing saved, the old "
      "levelling stays. Let it stand still on a flat floor and level again"};
  }
  return {Level{py_round(roll, 2), py_round(pitch, 2)}, ""};
}

std::string check_setting(const std::string & name, const YAML::Node & value)
{
  Kind k = kind_of(value);
  if (name == "in_use" || name == "invert_yaw") {
    return k == Kind::Bool ? "" : name + " must be true or false";
  }
  if (name == "port") {
    return (k == Kind::Str && !str_strip(value.Scalar()).empty()) ? "" :
           "port must be a device, e.g. /dev/ttyAMA3";
  }
  if (name == "box") {
    bool ok = k == Kind::Str && std::any_of(std::begin(BOXES), std::end(BOXES),
        [&](const char * b) {return value.Scalar() == b;});
    return ok ? "" : "box must be one of standing, lying";
  }
  if (name == "front") {
    bool ok = k == Kind::Str && std::any_of(std::begin(FRONTS), std::end(FRONTS),
        [&](const char * f) {return value.Scalar() == f;});
    return ok ? "" : "front must be one of +x, -x, +y, -y";
  }
  if (name == "level") {
    if (k == Kind::Null) {
      return "";
    }
    if (k == Kind::Map && is_number(value["roll_deg"]) && is_number(value["pitch_deg"])) {
      return "";
    }
    return "level must be empty or {roll_deg, pitch_deg}";
  }
  return "unknown setting " + name;
}

std::pair<Config, std::string> load_user(const std::string & path)
{
  Config cfg;
  if (!std::filesystem::exists(path)) {
    return {cfg, ""};
  }
  YAML::Node data;
  try {
    data = YAML::LoadFile(path);
  } catch (const std::exception & e) {
    std::string why = e.what();
    why = why.substr(0, why.find('\n'));
    return {cfg, path + ": cannot read it (" + why + "); using the defaults"};
  }
  if (kind_of(data) == Kind::Null) {
    return {cfg, ""};
  }
  if (!data.IsMap()) {
    return {cfg, path + ": not a list of settings; using the defaults"};
  }
  std::vector<std::string> errors;
  for (const char * k : {"in_use", "port", "box", "front", "invert_yaw", "level"}) {
    if (!data[k]) {
      continue;
    }
    YAML::Node v = data[k];
    std::string why = check_setting(k, v);
    if (!why.empty()) {
      errors.push_back(why);
      continue;
    }
    std::string key = k;
    if (key == "in_use") {cfg.in_use = as_bool(v);}
    if (key == "invert_yaw") {cfg.invert_yaw = as_bool(v);}
    if (key == "port") {cfg.port = v.Scalar();}
    if (key == "box") {cfg.box = v.Scalar();}
    if (key == "front") {cfg.front = v.Scalar();}
    if (key == "level") {
      if (kind_of(v) == Kind::Null) {
        cfg.level.reset();
      } else {
        cfg.level = Level{v["roll_deg"].as<double>(), v["pitch_deg"].as<double>()};
      }
    }
  }
  std::string err;
  for (size_t i = 0; i < errors.size(); ++i) {
    err += (i ? "; " : "") + errors[i];
  }
  return {cfg, err};
}

std::string user_file_text(const Config & cfg)
{
  std::ostringstream o;
  o << "# The BNO085 IMU's settings, written by the console (Setup → IMU) and the IMU node.\n";
  o << "in_use: " << (cfg.in_use ? "true" : "false") << "\n";
  o << "port: " << yaml_str(cfg.port) << "\n";
  o << "box: " << yaml_str(cfg.box) << "\n";
  o << "front: " << yaml_str(cfg.front) << "\n";
  o << "invert_yaw: " << (cfg.invert_yaw ? "true" : "false") << "\n";
  if (cfg.level) {
    o << "level:\n  roll_deg: " << yaml_float(cfg.level->roll_deg) << "\n  pitch_deg: "
      << yaml_float(cfg.level->pitch_deg) << "\n";
  } else {
    o << "level: null\n";
  }
  return o.str();
}

bool save_user(const std::string & path, const Config & cfg)
{
  namespace fs = std::filesystem;
  fs::path p(path);
  fs::path folder = p.has_parent_path() ? p.parent_path() : fs::path(".");
  std::error_code ec;
  fs::create_directories(folder, ec);
  std::string tmpl = (folder / ".imu-XXXXXX.yaml").string();
  std::vector<char> name(tmpl.begin(), tmpl.end());
  name.push_back('\0');
  int fd = mkstemps(name.data(), 5);
  if (fd < 0) {
    return false;
  }
  std::string text = user_file_text(cfg);
  bool ok = ::write(fd, text.data(), text.size()) == static_cast<ssize_t>(text.size());
  ok = (::fsync(fd) == 0) && ok;
  ::close(fd);
  if (!ok || std::rename(name.data(), path.c_str()) != 0) {
    std::remove(name.data());
    return false;
  }
  return true;
}

}  // namespace r2imu
