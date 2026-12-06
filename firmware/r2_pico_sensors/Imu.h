// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The IMU page's data. The BNO085 hangs on the Pi, not on the Pico: while the display shows the IMU
// page (DS IMU) the Pi sends, 5 times a second,
//   IMU <pitch> <roll> <heading> <rate> <tilt> <flags>
// integers in tenths: pitch and roll -900..900 degrees, heading 0..3599, tilt 0..1800, turn rate
// -32000..32000 degrees a second; flags bit 0 = the IMU is connected, bit 1 = it is levelled.
// Plain C++: test/test_imu.cpp runs anywhere.
#pragma once

#include <stdint.h>
#include <stdlib.h>

struct ImuView {
  int16_t pitch, roll, heading, rate, tilt;
  uint8_t flags;
  uint32_t at;          // millis() of the last good line
  bool any;             // a good line has come
};

constexpr uint32_t IMU_STALE_MS = 2000;     // no line this long: NOT CONNECTED
constexpr int IMU_BAR_FULL = 300;          // the tilt bar is full at 30.0 degrees

// One whole number from s, between lo and hi; s moves past it. False if there is none or it is out.
inline bool imuField(const char*& s, long lo, long hi, long& out) {
  while (*s == ' ') s++;
  if (!*s) return false;
  char* end;
  long v = strtol(s, &end, 10);
  if (end == s || (*end && *end != ' ') || v < lo || v > hi) return false;
  s = end;
  out = v;
  return true;
}

// The IMU line's arguments (after "IMU"): nullptr and v updated, or why not (v unchanged)
inline const char* parseImu(const char* args, ImuView& v, uint32_t now) {
  long f[6];
  const long lo[6] = {-900, -900, 0, -32000, 0, 0}, hi[6] = {900, 900, 3599, 32000, 1800, 3};
  for (int i = 0; i < 6; i++)
    if (!imuField(args, lo[i], hi[i], f[i])) return "bad IMU line";
  while (*args == ' ') args++;
  if (*args) return "bad IMU line";
  v.pitch = (int16_t)f[0];
  v.roll = (int16_t)f[1];
  v.heading = (int16_t)f[2];
  v.rate = (int16_t)f[3];
  v.tilt = (int16_t)f[4];
  v.flags = (uint8_t)f[5];
  v.at = now;
  v.any = true;
  return nullptr;
}

// Numbers worth showing: a line in the last 2 s, from an IMU that is connected
inline bool imuFresh(const ImuView& v, uint32_t now) {
  return v.any && now - v.at < IMU_STALE_MS && (v.flags & 1);
}

// How many of width pixels the tilt bar lights for tilt tenths of a degree (full at 30 degrees)
inline int tiltBar(int16_t tilt, int width) {
  if (tilt <= 0) return 0;
  if (tilt >= IMU_BAR_FULL) return width;
  return tilt * width / IMU_BAR_FULL;
}
