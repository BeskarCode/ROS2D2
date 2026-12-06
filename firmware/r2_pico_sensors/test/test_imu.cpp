// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Host test of the IMU page's data: the Pi's IMU line, how fresh it is, the tilt bar:
//   g++ -std=c++17 -Wall -I. test/test_imu.cpp -o /tmp/i && /tmp/i
#include <cstdio>
#include <cstring>

#include "Imu.h"

static int failures = 0;

static void check(bool ok, const char* what) {
  if (!ok) {
    printf("FAIL: %s\n", what);
    failures++;
  }
}

int main() {
  ImuView v{};
  check(!imuFresh(v, 0), "not fresh before any line");
  check(parseImu(" 21 -8 1350 40 23 3", v, 1000) == nullptr, "a good line");
  check(v.pitch == 21 && v.roll == -8 && v.heading == 1350 && v.rate == 40 && v.tilt == 23 && v.flags == 3,
        "its values");
  check(v.any && v.at == 1000, "kept with its time");
  check(parseImu(" 21 -8", v, 1100) != nullptr, "missing fields: error");
  check(v.heading == 1350 && v.at == 1000, "an error keeps the last good values");
  check(parseImu(" 21 -8 3600 0 0 1", v, 1100) != nullptr, "heading 360.0: error");
  check(parseImu(" 901 0 0 0 0 1", v, 1100) != nullptr, "pitch over 90: error");
  check(parseImu(" 0 0 0 0 1801 1", v, 1100) != nullptr, "tilt over 180: error");
  check(parseImu(" 0 0 0 32001 0 1", v, 1100) != nullptr, "rate out of range: error");
  check(parseImu(" a b c d e f", v, 1100) != nullptr, "letters: error");
  check(parseImu(" 0 0 0 0 0 1 9", v, 1100) != nullptr, "something after the flags: error");
  check(parseImu(" 0 0 0 0 0 4", v, 1100) != nullptr, "unknown flag: error");
  check(v.heading == 1350 && v.at == 1000, "still the last good values");
  check(imuFresh(v, 1000 + 1999), "fresh up to 2 s");
  check(!imuFresh(v, 1000 + 2000), "stale at 2 s");
  check(parseImu(" 0 0 0 0 0 2", v, 5000) == nullptr && !imuFresh(v, 5001), "not connected flag: not fresh");
  check(tiltBar(0, 100) == 0, "level: empty bar");
  check(tiltBar(150, 100) == 50, "15 degrees: half");
  check(tiltBar(900, 100) == 100, "beyond 30 degrees: full");
  check(tiltBar(-5, 100) == 0, "negative: empty");
  return failures ? 1 : 0;
}
