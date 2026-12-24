// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The BNO085's serial port, read in its own thread: it waits with poll() for bytes (no waking up
// every 10 ms to look), takes a frame's worth at a time, and opens the port again when it is lost.
#pragma once

#include <atomic>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <mutex>
#include <string>
#include <thread>

namespace r2imu
{

class SerialReader
{
public:
  using OnBytes = std::function<void(const uint8_t *, size_t)>;
  using OnOpen = std::function<void(bool ok, const std::string & why)>;   // why: the error when not ok
  using OnLost = std::function<void(const std::string & why)>;

  SerialReader(std::string port, int baud, double reconnect_sec, OnBytes on_bytes, OnOpen on_open, OnLost on_lost);
  ~SerialReader();
  void start();
  void stop();
  /** Another port: the open one is closed and the new one opened (now, not after reconnect_sec). */
  void set_port(const std::string & port);
  bool connected() const {return fd_.load() >= 0;}

private:
  void loop();
  bool open_port();
  void close_port();

  std::string port_;
  std::mutex port_mutex_;
  int baud_;
  double reconnect_sec_;
  OnBytes on_bytes_;
  OnOpen on_open_;
  OnLost on_lost_;
  std::atomic<int> fd_{-1};
  std::atomic<bool> stop_{false}, reopen_{false};
  std::thread thread_;
};

}  // namespace r2imu
