// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The BNO085's UART-RVC frames (= r2_imu_bno085/rvc.py): 0xAA 0xAA, then 17 bytes little-endian:
// index, yaw, pitch, roll (hundredths of a degree), x y z acceleration (mg), 4 reserved, checksum.
#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <vector>

namespace r2imu
{

constexpr double G_PER_MG = 9.80665 / 1000.0;   // m/s^2 per mg

struct Sample
{
  int index = 0;
  double yaw = 0.0, pitch = 0.0, roll = 0.0;    // degrees, -180..180
  std::array<double, 3> accel{0.0, 0.0, 0.0};   // m/s^2, x y z
};

/** Feed it whatever the serial port gives; it returns the whole, good frames. A frame only
    counts if its checksum agrees, so 0xAA 0xAA inside the data does not fool it. */
class RvcParser
{
public:
  std::vector<Sample> feed(const uint8_t * data, size_t n);
  int bad_frames() const {return bad_;}

private:
  std::vector<uint8_t> buf_;
  int bad_ = 0;
};

/** Turn rate in rad/s between two yaws, the short way round (179 -> -179 is +2 degrees). */
double yaw_rate(double prev_deg, double now_deg, double dt);

/** (x, y, z, w) for yaw about z, then pitch about y, then roll about x (ROS order). */
std::array<double, 4> quaternion(double yaw_deg, double pitch_deg, double roll_deg);

/** Degrees from level, from pitch and roll. */
double tilt_deg(double pitch_deg, double roll_deg);

/** Python's a % b for floats (the sign of b), which the Python code relies on. */
double py_mod(double a, double b);

}  // namespace r2imu
