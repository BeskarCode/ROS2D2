// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// rvc.cpp against the Python's cases (fixtures/rvc.txt).
#include <gtest/gtest.h>

#include "fixtures.hpp"
#include "r2_imu_bno085_cpp/rvc.hpp"

using r2imu::RvcParser;

static constexpr double EPS = 1e-9;

TEST(Rvc, FeedGivesTheSameSamplesAndBadFrames)
{
  auto all = fx::cases("rvc.txt", "feed");
  ASSERT_GE(all.size(), 10u);
  for (const auto & c : all) {
    RvcParser p;
    std::vector<r2imu::Sample> got;
    for (const auto & chunk : fx::split(c[0], ',')) {
      auto bytes = fx::hex(chunk);
      auto s = p.feed(bytes.data(), bytes.size());
      got.insert(got.end(), s.begin(), s.end());
    }
    EXPECT_EQ(p.bad_frames(), std::stoi(c[1])) << c[0];
    std::vector<std::string> want = c[2] == "-" ? std::vector<std::string>{} : fx::split(c[2], ',');
    ASSERT_EQ(got.size(), want.size()) << c[0];
    for (size_t i = 0; i < want.size(); ++i) {
      auto w = fx::split(want[i], ':');
      EXPECT_EQ(got[i].index, std::stoi(w[0]));
      EXPECT_NEAR(got[i].yaw, fx::num(w[1]), EPS);
      EXPECT_NEAR(got[i].pitch, fx::num(w[2]), EPS);
      EXPECT_NEAR(got[i].roll, fx::num(w[3]), EPS);
      for (int k = 0; k < 3; ++k) {
        EXPECT_NEAR(got[i].accel[k], fx::num(w[4 + k]), EPS);
      }
    }
  }
}

TEST(Rvc, Quaternion)
{
  auto all = fx::cases("rvc.txt", "quat");
  ASSERT_FALSE(all.empty());
  for (const auto & c : all) {
    auto q = r2imu::quaternion(fx::num(c[0]), fx::num(c[1]), fx::num(c[2]));
    for (int k = 0; k < 4; ++k) {
      EXPECT_NEAR(q[k], fx::num(c[3 + k]), EPS) << c[0] << " " << c[1] << " " << c[2];
    }
  }
}

TEST(Rvc, Tilt)
{
  for (const auto & c : fx::cases("rvc.txt", "tilt")) {
    EXPECT_NEAR(r2imu::tilt_deg(fx::num(c[0]), fx::num(c[1])), fx::num(c[2]), EPS);
  }
}

TEST(Rvc, YawRate)
{
  auto all = fx::cases("rvc.txt", "yawrate");
  ASSERT_FALSE(all.empty());
  for (const auto & c : all) {
    EXPECT_NEAR(r2imu::yaw_rate(fx::num(c[0]), fx::num(c[1]), fx::num(c[2])), fx::num(c[3]), EPS)
      << c[0] << " -> " << c[1];
  }
}
