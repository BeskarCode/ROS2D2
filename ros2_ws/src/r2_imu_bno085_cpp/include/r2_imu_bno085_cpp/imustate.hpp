// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// What the node keeps between frames and reports (= r2_imu_bno085/imustate.py).
#pragma once

#include <array>
#include <deque>
#include <optional>
#include <string>
#include <tuple>
#include <utility>
#include <vector>

#include "r2_imu_bno085_cpp/calib.hpp"
#include "r2_imu_bno085_cpp/pyfmt.hpp"
#include "r2_imu_bno085_cpp/rvc.hpp"

namespace r2imu
{

constexpr double WINDOW = 1.0;   // seconds

/** Frames of the last second: fps, the biggest knock, the chip's roll/pitch for Level here. */
class Stats
{
public:
  /** Count a frame; returns its acceleration without gravity (R2's axes, m/s²). */
  std::array<double, 3> frame(double t, double r2_pitch, double r2_roll, std::array<double, 3> accel_r2);
  void raw(double t, double roll, double pitch);
  int fps(double now);
  double bump(double now);
  std::vector<std::pair<double, double>> last_second(double now);

private:
  std::deque<std::pair<double, double>> frames_;           // (t, |linear acceleration|)
  std::deque<std::tuple<double, double, double>> raw_;     // (t, roll, pitch) of the chip
};

/** R2 hit something: a sudden horizontal change of acceleration above threshold m/s², once per
    knock (hold_s after one). threshold 0 = off. a: R2's axes, gravity in. */
class Impact
{
public:
  explicit Impact(double threshold, double hold_s = 1.0);
  std::optional<double> step(double t, std::array<double, 3> a);

private:
  static constexpr double BASE_S = 0.5;
  double threshold_, hold_s_;
  std::optional<double> last_;
  std::optional<std::array<double, 2>> base_;
  double t_ = 0.0;
};

struct StatusIn
{
  bool connected = false;
  std::string port;
  int fps = 0;
  int bad_frames = 0;
  Config cfg;
  std::optional<double> last_frame_age, bump;
  bool simulate = false;
  std::string error;
};

/** The /imu/status JSON the console reads: the same text as the Python's json.dumps. */
std::string status_json(const StatusIn & s);

/** A pretend frame at time t: R2 turning slowly, tilting a little, being pushed about. */
Sample sim_sample(double t, int index);

/** Publish one frame in this many (at least 1). */
int publish_every(double rate_hz, double publish_hz);

}  // namespace r2imu
