// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// How the board sits in R2 and its settings file (= r2_imu_bno085/calib.py).
#pragma once

#include <yaml-cpp/yaml.h>

#include <array>
#include <optional>
#include <string>
#include <utility>
#include <vector>

#include "r2_imu_bno085_cpp/pyfmt.hpp"

namespace r2imu
{

constexpr double G = 9.80665;
constexpr size_t LEVEL_MIN_SAMPLES = 50;   // half a second at 100 frames a second
constexpr double LEVEL_STILL_DEG = 1.0;    // every frame of the last second this close to the mean

struct Level
{
  double roll_deg = 0.0, pitch_deg = 0.0;
};

/** ~/.config/ros2d2/imu.yaml (DEFAULTS as in calib.py). */
struct Config
{
  bool in_use = true;
  std::string port = "/dev/ttyAMA3";
  std::string box = "standing";
  std::string front = "+x";
  bool invert_yaw = false;
  std::optional<Level> level;
};

/** How the board sits in R2: the levelling and which printed arrow points to R2's front. */
class Mount
{
public:
  Mount(std::optional<Level> level, const std::string & front);
  /** The chip's yaw, pitch, roll (degrees) as R2's: euler(Rz(yaw)·Rx(pitch)·Ry(roll)·Mᵀ).
      In RVC mode the chip calls pitch the turn about its X axis and roll the one about Y. */
  std::array<double, 3> to_r2(double yaw, double pitch, double roll) const;
  /** A vector in the chip's axes (acceleration, turn rate) in R2's. */
  std::array<double, 3> vec(std::array<double, 3> v) const;

private:
  std::array<std::array<double, 3>, 3> m_{}, mt_{};
};

/** Acceleration in R2's axes without gravity, m/s². */
std::array<double, 3> linear_accel(double pitch, double roll, std::array<double, 3> a);

/** The chip's (roll, pitch) of the last second -> the levelling, or none and why not. */
std::pair<std::optional<Level>, std::string> level_from(const std::vector<std::pair<double, double>> & roll_pitch);

/** "" if `value` (as read from YAML) is good for `name`, else why not. */
std::string check_setting(const std::string & name, const YAML::Node & value);

/** The user's settings over the defaults, and what was wrong with the file ("" if nothing). */
std::pair<Config, std::string> load_user(const std::string & path);

/** The text save_user writes (the same as the Python's yaml.safe_dump). */
std::string user_file_text(const Config & cfg);

/** Write the settings all at once (a temporary file renamed): a cut never leaves half a file. */
bool save_user(const std::string & path, const Config & cfg);

}  // namespace r2imu
