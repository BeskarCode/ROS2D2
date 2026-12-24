// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// imustate.cpp against the Python's cases (fixtures/imustate.txt).
#include <gtest/gtest.h>

#include "fixtures.hpp"
#include "r2_imu_bno085_cpp/imustate.hpp"

static constexpr double EPS = 1e-9;

TEST(ImuState, Stats)
{
  auto all = fx::cases("imustate.txt", "stats");
  ASSERT_EQ(all.size(), 1u);
  r2imu::Stats st;
  int queries = 0;
  for (const auto & op : all[0]) {
    auto p = fx::split(op, ':');
    if (p[0] == "f") {
      auto lin = st.frame(fx::num(p[1]), fx::num(p[2]), fx::num(p[3]), {fx::num(p[4]), fx::num(p[5]), fx::num(p[6])});
      for (int k = 0; k < 3; ++k) {
        EXPECT_NEAR(lin[k], fx::num(p[7 + k]), EPS);
      }
    } else if (p[0] == "r") {
      st.raw(fx::num(p[1]), fx::num(p[2]), fx::num(p[3]));
    } else {
      ++queries;
      double now = fx::num(p[1]);
      EXPECT_EQ(st.fps(now), std::stoi(p[2])) << op;
      EXPECT_NEAR(st.bump(now), fx::num(p[3]), EPS) << op;
      auto last = st.last_second(now);
      std::vector<std::string> want = p[4] == "-" ? std::vector<std::string>{} : fx::split(p[4], ';');
      ASSERT_EQ(last.size(), want.size()) << op;
      for (size_t i = 0; i < want.size(); ++i) {
        auto rp = fx::split(want[i], '/');
        EXPECT_NEAR(last[i].first, fx::num(rp[0]), EPS);
        EXPECT_NEAR(last[i].second, fx::num(rp[1]), EPS);
      }
    }
  }
  EXPECT_GE(queries, 8);
}

TEST(ImuState, ImpactOncePerKnock)
{
  auto all = fx::cases("imustate.txt", "impact");
  ASSERT_GE(all.size(), 3u);
  for (const auto & c : all) {
    r2imu::Impact im(fx::num(c[0]), fx::num(c[1]));
    for (size_t i = 2; i < c.size(); ++i) {
      auto p = fx::split(c[i], ':');
      auto got = im.step(fx::num(p[0]), {fx::num(p[1]), fx::num(p[2]), fx::num(p[3])});
      auto want = fx::opt(p[4]);
      ASSERT_EQ(got.has_value(), want.has_value()) << c[0] << " " << c[i];
      if (want) {
        EXPECT_NEAR(*got, *want, EPS);
      }
    }
  }
}

TEST(ImuState, StatusJsonIsThePythonText)
{
  auto all = fx::cases("imustate.txt", "status");
  ASSERT_GE(all.size(), 6u);
  for (const auto & c : all) {
    r2imu::StatusIn s;
    s.connected = fx::flag(c[0]);
    s.port = fx::text(c[1]);
    s.fps = std::stoi(c[2]);
    s.bad_frames = std::stoi(c[3]);
    s.cfg.in_use = fx::flag(c[4]);
    s.cfg.box = fx::text(c[5]);
    s.cfg.front = fx::text(c[6]);
    s.cfg.invert_yaw = fx::flag(c[7]);
    if (c[8] != "None") {
      auto rp = fx::split(c[8], ':');
      s.cfg.level = r2imu::Level{fx::num(rp[0]), fx::num(rp[1])};
    }
    s.last_frame_age = fx::opt(c[9]);
    s.bump = fx::opt(c[10]);
    s.simulate = fx::flag(c[11]);
    s.error = fx::text(c[12]);
    EXPECT_EQ(r2imu::status_json(s), fx::text(c[13]));
  }
}

TEST(ImuState, PyFloatWritesAsJsonDumps)
{
  auto all = fx::cases("imustate.txt", "pyfloat");
  ASSERT_GE(all.size(), 13u);
  for (const auto & c : all) {
    EXPECT_EQ(r2imu::py_float(fx::num(c[0])), fx::text(c[1])) << c[0];
  }
}

TEST(ImuState, SimSample)
{
  auto all = fx::cases("imustate.txt", "sim");
  ASSERT_GE(all.size(), 10u);
  for (const auto & c : all) {
    auto s = r2imu::sim_sample(fx::num(c[0]), std::stoi(c[1]));
    EXPECT_EQ(s.index, std::stoi(c[2]));
    EXPECT_NEAR(s.yaw, fx::num(c[3]), EPS) << c[0];
    EXPECT_NEAR(s.pitch, fx::num(c[4]), EPS);
    EXPECT_NEAR(s.roll, fx::num(c[5]), EPS);
    for (int k = 0; k < 3; ++k) {
      EXPECT_NEAR(s.accel[k], fx::num(c[6 + k]), EPS) << c[0];
    }
  }
}

TEST(ImuState, PublishEvery)
{
  auto all = fx::cases("imustate.txt", "pubevery");
  ASSERT_GE(all.size(), 8u);
  for (const auto & c : all) {
    EXPECT_EQ(r2imu::publish_every(fx::num(c[0]), fx::num(c[1])), std::stoi(c[2])) << c[0] << " " << c[1];
  }
}
