// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
#include "r2_imu_bno085_cpp/rvc.hpp"

#include <algorithm>
#include <string>
#include <cmath>

namespace r2imu
{

namespace
{
constexpr size_t BODY_LEN = 17;
constexpr size_t FRAME_LEN = 2 + BODY_LEN;
constexpr double DEG = M_PI / 180.0;

bool checksum_ok(const uint8_t * body)
{
  unsigned sum = 0;
  for (size_t i = 0; i < 16; ++i) {
    sum += body[i];
  }
  return (sum & 0xFF) == body[16];
}

int16_t le16(const uint8_t * p) {return static_cast<int16_t>(p[0] | (p[1] << 8));}

// where the next 0xAA 0xAA starts, or npos
size_t find_header(const std::vector<uint8_t> & b)
{
  for (size_t i = 0; i + 1 < b.size(); ++i) {
    if (b[i] == 0xAA && b[i + 1] == 0xAA) {
      return i;
    }
  }
  return std::string::npos;
}
}  // namespace

std::vector<Sample> RvcParser::feed(const uint8_t * data, size_t n)
{
  buf_.insert(buf_.end(), data, data + n);
  std::vector<Sample> out;
  while (true) {
    size_t at = find_header(buf_);
    if (at == std::string::npos) {
      if (buf_.size() > 1) {               // keep a lone 0xAA: the other half may come next
        buf_.erase(buf_.begin(), buf_.end() - 1);
      }
      return out;
    }
    if (buf_.size() - at < FRAME_LEN) {
      buf_.erase(buf_.begin(), buf_.begin() + at);
      return out;
    }
    const uint8_t * body = buf_.data() + at + 2;
    if (!checksum_ok(body)) {
      // 0xAA 0xAA 0xAA: a stray 0xAA before the real header (or index 0xAA). Try one byte on
      // before calling it bad; wait for that byte if it has not come yet.
      if (body[0] == 0xAA) {
        if (buf_.size() - at < FRAME_LEN + 1) {
          buf_.erase(buf_.begin(), buf_.begin() + at);
          return out;
        }
        if (checksum_ok(buf_.data() + at + 3)) {
          buf_.erase(buf_.begin(), buf_.begin() + at + 1);
          continue;
        }
      }
      ++bad_;
      buf_.erase(buf_.begin(), buf_.begin() + at + 1);   // look for the next header one byte on
      continue;
    }
    Sample s;
    s.index = body[0];
    s.yaw = le16(body + 1) / 100.0;
    s.pitch = le16(body + 3) / 100.0;
    s.roll = le16(body + 5) / 100.0;
    for (int k = 0; k < 3; ++k) {
      s.accel[k] = le16(body + 7 + 2 * k) * G_PER_MG;
    }
    out.push_back(s);
    buf_.erase(buf_.begin(), buf_.begin() + at + FRAME_LEN);
  }
}

double py_mod(double a, double b)
{
  double r = std::fmod(a, b);
  if (r != 0.0 && ((r < 0) != (b < 0))) {
    r += b;
  }
  return r;
}

double yaw_rate(double prev_deg, double now_deg, double dt)
{
  if (dt <= 0) {
    return 0.0;
  }
  double d = py_mod(now_deg - prev_deg + 180.0, 360.0) - 180.0;
  return d * DEG / dt;
}

std::array<double, 4> quaternion(double yaw_deg, double pitch_deg, double roll_deg)
{
  double cy = std::cos(yaw_deg * DEG / 2), sy = std::sin(yaw_deg * DEG / 2);
  double cp = std::cos(pitch_deg * DEG / 2), sp = std::sin(pitch_deg * DEG / 2);
  double cr = std::cos(roll_deg * DEG / 2), sr = std::sin(roll_deg * DEG / 2);
  return {sr * cp * cy - cr * sp * sy,
    cr * sp * cy + sr * cp * sy,
    cr * cp * sy - sr * sp * cy,
    cr * cp * cy + sr * sp * sy};
}

double tilt_deg(double pitch_deg, double roll_deg)
{
  double c = std::cos(pitch_deg * DEG) * std::cos(roll_deg * DEG);
  return std::acos(std::max(-1.0, std::min(1.0, c))) / DEG;
}

}  // namespace r2imu
