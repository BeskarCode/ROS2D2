// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// calib.cpp against the Python's cases (fixtures/calib.txt).
#include <gtest/gtest.h>
#include <yaml-cpp/yaml.h>

#include <cstdio>
#include <filesystem>
#include <fstream>

#include "fixtures.hpp"
#include "r2_imu_bno085_cpp/calib.hpp"

using r2imu::Config;
using r2imu::Level;

static constexpr double EPS = 1e-9;

static std::optional<Level> level_of(const std::string & s)
{
  if (s == "None") {
    return std::nullopt;
  }
  auto p = fx::split(s, ':');
  return Level{fx::num(p[0]), fx::num(p[1])};
}

// IN_USE PORT BOX FRONT INVERT_YAW LEVEL from field i on
static Config config_of(const std::vector<std::string> & c, size_t i)
{
  Config cfg;
  cfg.in_use = fx::flag(c[i]);
  cfg.port = fx::text(c[i + 1]);
  cfg.box = fx::text(c[i + 2]);
  cfg.front = fx::text(c[i + 3]);
  cfg.invert_yaw = fx::flag(c[i + 4]);
  cfg.level = level_of(c[i + 5]);
  return cfg;
}

static void expect_config(const Config & got, const Config & want, const std::string & why)
{
  EXPECT_EQ(got.in_use, want.in_use) << why;
  EXPECT_EQ(got.port, want.port) << why;
  EXPECT_EQ(got.box, want.box) << why;
  EXPECT_EQ(got.front, want.front) << why;
  EXPECT_EQ(got.invert_yaw, want.invert_yaw) << why;
  ASSERT_EQ(got.level.has_value(), want.level.has_value()) << why;
  if (want.level) {
    EXPECT_NEAR(got.level->roll_deg, want.level->roll_deg, EPS) << why;
    EXPECT_NEAR(got.level->pitch_deg, want.level->pitch_deg, EPS) << why;
  }
}

TEST(Calib, Mount)
{
  auto all = fx::cases("calib.txt", "mount");
  ASSERT_GE(all.size(), 80u);
  for (const auto & c : all) {
    r2imu::Mount m(level_of(c[0]), c[1]);
    auto o = m.to_r2(fx::num(c[2]), fx::num(c[3]), fx::num(c[4]));
    auto v = m.vec({fx::num(c[8]), fx::num(c[9]), fx::num(c[10])});
    for (int k = 0; k < 3; ++k) {
      EXPECT_NEAR(o[k], fx::num(c[5 + k]), EPS) << c[0] << " " << c[1] << " " << c[2];
      EXPECT_NEAR(v[k], fx::num(c[11 + k]), EPS) << c[0] << " " << c[1];
    }
  }
}

TEST(Calib, LinearAccel)
{
  for (const auto & c : fx::cases("calib.txt", "linacc")) {
    auto o = r2imu::linear_accel(fx::num(c[0]), fx::num(c[1]), {fx::num(c[2]), fx::num(c[3]), fx::num(c[4])});
    for (int k = 0; k < 3; ++k) {
      EXPECT_NEAR(o[k], fx::num(c[5 + k]), EPS);
    }
  }
}

TEST(Calib, LevelFromRoundsLikePython)
{
  auto all = fx::cases("calib.txt", "level");
  ASSERT_GE(all.size(), 8u);
  for (const auto & c : all) {
    std::vector<std::pair<double, double>> s;
    if (c[3] != "-") {
      for (const auto & rp : fx::split(c[3], ',')) {
        auto p = fx::split(rp, ':');
        s.emplace_back(fx::num(p[0]), fx::num(p[1]));
      }
    }
    auto [lvl, why] = r2imu::level_from(s);
    EXPECT_EQ(why, fx::text(c[2]));
    ASSERT_EQ(lvl.has_value(), c[0] != "None") << why;
    if (lvl) {
      EXPECT_NEAR(lvl->roll_deg, fx::num(c[0]), EPS);
      EXPECT_NEAR(lvl->pitch_deg, fx::num(c[1]), EPS);
    }
  }
}

TEST(Calib, PyRound)
{
  EXPECT_DOUBLE_EQ(r2imu::py_round(0.125, 2), 0.12);
  EXPECT_DOUBLE_EQ(r2imu::py_round(0.375, 2), 0.38);
  EXPECT_DOUBLE_EQ(r2imu::py_round(2.675, 2), 2.67);     // 2.675 is 2.67499999... as a double
  EXPECT_DOUBLE_EQ(r2imu::py_round(-0.005, 2), -0.01);
  EXPECT_DOUBLE_EQ(r2imu::py_round(1.5, 0), 2.0);
  EXPECT_DOUBLE_EQ(r2imu::py_round(2.5, 0), 2.0);
}

TEST(Calib, CheckSetting)
{
  auto all = fx::cases("calib.txt", "check");
  ASSERT_GE(all.size(), 20u);
  for (const auto & c : all) {
    EXPECT_EQ(r2imu::check_setting(c[0], YAML::Load(fx::text(c[1]))), fx::text(c[2]))
      << c[0] << " = " << fx::text(c[1]);
  }
}

TEST(Calib, LoadUser)
{
  auto dir = std::filesystem::temp_directory_path() / "r2imu_test_load";
  std::filesystem::create_directories(dir);
  auto path = (dir / "imu.yaml").string();
  auto all = fx::cases("calib.txt", "load");
  ASSERT_GE(all.size(), 13u);
  for (const auto & c : all) {
    std::filesystem::remove(path);
    if (c[0] != "-") {
      std::ofstream(path, std::ios::binary) << fx::text(c[0]);
    }
    auto [cfg, err] = r2imu::load_user(path);
    std::string why = c[0] == "-" ? "(no file)" : fx::text(c[0]);
    expect_config(cfg, config_of(c, 1), why);
    std::string want = fx::text(c[7]);
    for (auto at = want.find("{PATH}"); at != std::string::npos; at = want.find("{PATH}")) {
      want.replace(at, 6, path);
    }
    auto cut = want.find("cannot read it (");
    if (cut != std::string::npos) {                       // PyYAML's own words inside the brackets
      cut += std::string("cannot read it (").size();
      EXPECT_EQ(err.substr(0, cut), want.substr(0, cut)) << why;
      auto tail = std::string("); using the defaults");
      ASSERT_GE(err.size(), tail.size()) << why;
      EXPECT_EQ(err.substr(err.size() - tail.size()), tail) << why;
    } else {
      EXPECT_EQ(err, want) << why;
    }
  }
  std::filesystem::remove_all(dir);
}

TEST(Calib, SaveUserWritesWhatPythonWrites)
{
  auto dir = std::filesystem::temp_directory_path() / "r2imu_test_save";
  std::filesystem::remove_all(dir);
  auto path = (dir / "sub" / "imu.yaml").string();
  auto all = fx::cases("calib.txt", "save");
  ASSERT_GE(all.size(), 4u);
  for (const auto & c : all) {
    Config cfg = config_of(c, 0);
    EXPECT_EQ(r2imu::user_file_text(cfg), fx::text(c[6]));
    ASSERT_TRUE(r2imu::save_user(path, cfg));
    std::ifstream in(path, std::ios::binary);
    std::string got((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
    EXPECT_EQ(got, fx::text(c[6]));
    auto [back, err] = r2imu::load_user(path);              // what it saves it reads back the same
    EXPECT_EQ(err, "");
    expect_config(back, cfg, "read back");
  }
  size_t files = 0;
  for (auto & e : std::filesystem::directory_iterator(dir / "sub")) {
    (void)e;
    ++files;
  }
  EXPECT_EQ(files, 1u);                                      // no temporary left behind
  std::filesystem::remove_all(dir);
}
