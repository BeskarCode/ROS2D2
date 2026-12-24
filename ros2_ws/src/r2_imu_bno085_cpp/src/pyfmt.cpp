// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
#include "r2_imu_bno085_cpp/pyfmt.hpp"

#include <charconv>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <string>

namespace r2imu
{

std::string py_float(double v)
{
  if (std::isnan(v)) {
    return "nan";
  }
  if (std::isinf(v)) {
    return v > 0 ? "inf" : "-inf";
  }
  // the shortest round-trip digits, in scientific form: d.ddddde±X
  char buf[64];
  auto res = std::to_chars(buf, buf + sizeof(buf), v, std::chars_format::scientific);
  std::string sci(buf, res.ptr);
  bool neg = sci[0] == '-';
  if (neg) {
    sci.erase(0, 1);
  }
  auto e = sci.find('e');
  std::string mant = sci.substr(0, e);
  int exp = std::atoi(sci.c_str() + e + 1);
  std::string digits;
  for (char c : mant) {
    if (c != '.') {
      digits += c;
    }
  }
  std::string out;
  if (exp >= -4 && exp < 16) {               // Python's repr is fixed for 1e-4 <= |v| < 1e16
    if (exp < 0) {
      out = "0." + std::string(-exp - 1, '0') + digits;
    } else if (static_cast<int>(digits.size()) <= exp + 1) {
      out = digits + std::string(exp + 1 - digits.size(), '0') + ".0";
    } else {
      out = digits.substr(0, exp + 1) + "." + digits.substr(exp + 1);
    }
    return (neg ? "-" : "") + out;
  }
  out = digits.substr(0, 1);
  if (digits.size() > 1) {
    out += "." + digits.substr(1);
  }
  char ex[16];                               // e-308 at most; room for any int (g++ 15 checks)
  std::snprintf(ex, sizeof(ex), "e%c%02d", exp < 0 ? '-' : '+', std::abs(exp));
  return (neg ? "-" : "") + out + ex;
}

std::string yaml_float(double v)
{
  std::string s = py_float(v);
  auto e = s.find('e');
  if (e != std::string::npos && s.find('.') == std::string::npos) {
    s.insert(e, ".0");
  }
  return s;
}

double py_sum(const std::vector<double> & xs)
{
  double total = 0.0, c = 0.0;
  for (double x : xs) {
    double t = total + x;
    if (std::fabs(total) >= std::fabs(x)) {
      c += (total - t) + x;
    } else {
      c += (x - t) + total;
    }
    total = t;
  }
  if (c != 0.0 && std::isfinite(c)) {
    total += c;
  }
  return total;
}

double py_round(double v, int ndigits)
{
  if (!std::isfinite(v)) {
    return v;
  }
  // printf rounds the exact binary value correctly, ties to even: what Python's round does
  char buf[512];
  std::snprintf(buf, sizeof(buf), "%.*f", ndigits, v);
  return std::strtod(buf, nullptr);
}

}  // namespace r2imu
