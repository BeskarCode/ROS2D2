// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Reads the cases test/make_fixtures.py writes (the Python IMU is the referee): one case a line,
// fields split by single spaces (an empty field stays), floats as Python's repr, None, text
// percent-encoded. Tests only.
#pragma once

#include <cstdlib>
#include <fstream>
#include <optional>
#include <sstream>
#include <string>
#include <vector>

#ifndef FIXTURES_DIR
#error "FIXTURES_DIR must be defined (CMakeLists.txt)"
#endif

namespace fx
{

inline std::vector<std::string> split(const std::string & s, char sep)
{
  std::vector<std::string> out;
  std::string cur;
  for (char c : s) {
    if (c == sep) {
      out.push_back(cur);
      cur.clear();
    } else {
      cur += c;
    }
  }
  out.push_back(cur);
  return out;
}

/** Every case of this kind in fixtures/<file>, each as its fields after the kind. */
inline std::vector<std::vector<std::string>> cases(const std::string & file, const std::string & kind)
{
  std::ifstream in(std::string(FIXTURES_DIR) + "/" + file);
  std::vector<std::vector<std::string>> out;
  std::string line;
  while (std::getline(in, line)) {
    if (line.empty() || line[0] == '#') {
      continue;
    }
    auto f = split(line, ' ');
    if (f[0] == kind) {
      out.emplace_back(f.begin() + 1, f.end());
    }
  }
  return out;
}

inline double num(const std::string & s) {return std::strtod(s.c_str(), nullptr);}

inline std::optional<double> opt(const std::string & s)
{
  if (s == "None") {
    return std::nullopt;
  }
  return num(s);
}

inline bool flag(const std::string & s) {return s == "True";}

inline std::string text(const std::string & s)
{
  std::string out;
  for (size_t i = 0; i < s.size(); ++i) {
    if (s[i] == '%' && i + 2 < s.size()) {
      out += static_cast<char>(std::stoi(s.substr(i + 1, 2), nullptr, 16));
      i += 2;
    } else {
      out += s[i];
    }
  }
  return out;
}

inline std::vector<uint8_t> hex(const std::string & s)
{
  std::vector<uint8_t> out;
  for (size_t i = 0; i + 1 < s.size(); i += 2) {
    out.push_back(static_cast<uint8_t>(std::stoi(s.substr(i, 2), nullptr, 16)));
  }
  return out;
}

}  // namespace fx
