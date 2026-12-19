# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""R2 IMU node for the Adafruit BNO085 in UART-RVC mode, on a Pi UART.

Topics:
  out  /imu/data    sensor_msgs/Imu    R2's attitude (fused by the chip, corrected to R2's axes), turn
                                       rate (worked out from the angles: RVC sends none), acceleration;
                                       publish_hz a second (50: every other frame; nobody reads it
                                       faster than 20 Hz). The tilt, bump and status use every frame.
  out  /imu/tilt    std_msgs/Float32   degrees from level, 10 times a second
  out  /imu/impact  std_msgs/Float32   R2 hit something: the knock's horizontal acceleration (m/s²), once
                                       per knock, above impact_ms2 (the Mega bridge stops the feet)
  out  /imu/status  std_msgs/String    JSON twice a second for the console (Setup → IMU)
Services (std_srvs/Trigger, the message is the console's toast):
  /imu/level_here          R2 still on a flat floor: its tilt now is 0 (saved)
  /imu/heading_zero        where R2 points now is heading 0 (until the node restarts)
  /imu/forget_calibration  drop the levelling (saved)

Settings: ~/.config/ros2d2/imu.yaml (the console writes it) wins over the package's config/imu.yaml.
in_use, port, box, front and invert_yaw change live (set_parameters) and are saved. With in_use false
the node keeps reading and reporting but publishes no /imu/data nor /imu/tilt. The other parameters
are read once, at start.

The same /imu/data as r2_imu (MPU6050 + Madgwick), so whatever uses it does not care which IMU R2 has.
Heading starts at 0 where R2 points when the node starts (zero_yaw): RVC's yaw counts from power-on.
simulate:=true: no board, a pretend IMU, to try the console.

Cheap on the Pi 4: a reader thread takes what the port has every READ_EVERY (10 ms, about one frame;
a plain os.read on the non-blocking port: half of pyserial's read() cost, and never stuck on a dead
port), the maths per frame is written out (calib.Mount.to_r2, linear_accel), /imu/data goes out at
publish_hz, and the node spins in the EventsExecutor (r2_sensors.spin).
"""

import os
import select
import threading
import time

from geometry_msgs.msg import TransformStamped
from rcl_interfaces.msg import ParameterDescriptor, SetParametersResult
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import Imu
from std_msgs.msg import Float32, String
from std_srvs.srv import Trigger
from tf2_msgs.msg import TFMessage

from r2_imu_bno085.calib import Mount, check_setting, level_from, load_user, save_user
from r2_imu_bno085.imustate import Impact, Stats, publish_every, sim_sample, status
from r2_imu_bno085.rvc import FRAME_LEN, RvcParser, quaternion, tilt_deg, yaw_rate

# Rough noise, as variances for the message (to tune on the droid)
ORIENT_VAR = 0.01 ** 2     # rad^2
RATE_VAR = 0.02 ** 2       # (rad/s)^2, from differences of 0.01 degree steps
ACCEL_VAR = 0.05 ** 2      # (m/s^2)^2
LIVE = ("in_use", "port", "box", "front", "invert_yaw")     # the console changes these, and they are saved
TILT_EVERY = 0.1           # s between /imu/tilt messages (nobody needs it faster)
READ_EVERY = 0.01          # s between reads of the port (a frame every 10 ms at 100 Hz)


def _diag(v):
    return [v, 0.0, 0.0, 0.0, v, 0.0, 0.0, 0.0, v]


ORIENT_COV, RATE_COV, ACCEL_COV = _diag(ORIENT_VAR), _diag(RATE_VAR), _diag(ACCEL_VAR)


def _wrap(d):
    return (d + 180.0) % 360.0 - 180.0


class Bno085Node(Node):
    def __init__(self):
        super().__init__("imu")
        p = self.declare_parameter
        p("port", "/dev/ttyAMA3", ParameterDescriptor(description="The Pi UART the BNO085's SDA (its TX) goes to"))
        p("baud", 115200)
        p("rate_hz", 100.0, ParameterDescriptor(description="Frames a second the BNO085 sends in RVC mode"))
        p("publish_hz", 50.0, ParameterDescriptor(
            description="/imu/data a second (a divisor of rate_hz: 50 = every other frame)"))
        p("frame_id", "imu_link")
        for axis in ("x", "y", "z"):
            p(axis, 0.30 if axis == "z" else 0.0, ParameterDescriptor(
                description=f"Where the board sits on R2 (base_link, metres): {axis}"))
        p("zero_yaw", True, ParameterDescriptor(description="Heading 0 = where R2 points when the node starts"))
        p("invert_yaw", False, ParameterDescriptor(description="If turning left makes heading go down"))
        p("in_use", True, ParameterDescriptor(description="false: read and report, but publish no /imu/data"))
        p("box", "standing", ParameterDescriptor(description="standing (board on the floor) or lying (on the divider)"))
        p("front", "+x", ParameterDescriptor(description="Which of the board's arrows points to R2's front: +x -x +y -y"))
        p("simulate", False, ParameterDescriptor(description="No board: a pretend IMU, to try the console"))
        p("user_file", "~/.config/ros2d2/imu.yaml")
        p("tilt_warn_deg", 20.0)
        p("impact_ms2", 9.0, ParameterDescriptor(
            description="A knock ahead/back or sideways above this (m/s², no gravity) is an impact: 0 = off"))
        p("stale_sec", 0.5, ParameterDescriptor(description="No frame this long = warn"))
        p("reconnect_sec", 5.0)

        # read once (the live ones are in self.cfg): no parameter lookups 100 times a second
        self.baud = self.param("baud")
        self.rate_hz = self.param("rate_hz")
        self.publish_every = publish_every(self.rate_hz, self.param("publish_hz"))
        self.frame_n = 0
        self.frame_id = self.param("frame_id")
        self.zero_yaw = self.param("zero_yaw")
        self.tilt_warn = self.param("tilt_warn_deg")
        self.impact = Impact(self.param("impact_ms2"))
        self.stale_sec = self.param("stale_sec")
        self.reconnect_sec = self.param("reconnect_sec")

        # the user's file wins: load it, and put its values in the parameters before anyone can change them
        self.user_file = os.path.expanduser(self.param("user_file"))
        self.cfg, self.file_error = load_user(self.user_file)
        if self.file_error:
            self.get_logger().warning(self.file_error)
        self.set_parameters([Parameter(k, value=self.cfg[k]) for k in LIVE])
        self.mount = Mount(self.cfg["level"], self.cfg["front"])
        self.add_on_set_parameters_callback(self._on_params)

        self.pub_imu = self.create_publisher(Imu, "/imu/data", 10)
        self.pub_tilt = self.create_publisher(Float32, "/imu/tilt", 10)
        self.pub_impact = self.create_publisher(Float32, "/imu/impact", 10)
        self.pub_status = self.create_publisher(String, "/imu/status", 10)
        self._publish_tf()
        self.create_service(Trigger, "/imu/level_here", self._level_here)
        self.create_service(Trigger, "/imu/heading_zero", self._heading_zero)
        self.create_service(Trigger, "/imu/forget_calibration", self._forget)

        # the reader thread and the executor (services, parameters, status) share what follows
        self.lock = threading.RLock()
        self.ser = None
        self.parser = RvcParser()
        self.stats = Stats()
        self.prev = None                  # (index, yaw, pitch, roll) of R2, for the rates
        self.last_chip = None             # the last frame, to keep heading continuous when the mount changes
        self.last_r2_yaw = None
        self.yaw0 = None
        self.last_at = None
        self.tilt_at = 0.0
        self.next_try = 0.0
        self.bad_logged = 0
        self._stop = threading.Event()
        # Ctrl-C (or the launch's SIGINT) shuts the context down before destroy_node runs: stop the reader
        # then, or it publishes into a dead context ("publisher's context is invalid")
        self.context.on_shutdown(self._stop.set)
        self._reader = None
        self.simulate = self.param("simulate")
        if self.simulate:
            self.sim_t0, self.sim_i = time.monotonic(), 0
            self.create_timer(0.01, self._sim_tick)
            self.get_logger().info("simulate: a pretend BNO085, no board needed")
        else:
            self._reader = threading.Thread(target=self._read_loop, daemon=True)
            self._reader.start()
        self.create_timer(0.5, self._status)

    def param(self, name):
        return self.get_parameter(name).value

    def _publish_tf(self):
        """base_link -> imu_link once, latched on /tf_static (as r2_sensors' sensor_tf does for the
        distance sensors). No rotation: /imu/data is already in R2's axes."""
        latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL,
                             reliability=ReliabilityPolicy.RELIABLE)
        self.pub_tf = self.create_publisher(TFMessage, "/tf_static", latched)
        t = TransformStamped()
        t.header.stamp = self.get_clock().now().to_msg()
        t.header.frame_id, t.child_frame_id = "base_link", self.frame_id
        t.transform.translation.x = float(self.param("x"))
        t.transform.translation.y = float(self.param("y"))
        t.transform.translation.z = float(self.param("z"))
        t.transform.rotation.w = 1.0
        self.pub_tf.publish(TFMessage(transforms=[t]))

    # ---- settings: checked, applied and saved ----
    def _on_params(self, params):
        changes = {}
        for prm in params:
            if prm.name in LIVE:
                why = check_setting(prm.name, prm.value)
                if why:
                    return SetParametersResult(successful=False, reason=why)
                changes[prm.name] = prm.value
        if not changes:
            return SetParametersResult(successful=True)
        with self.lock:
            new = dict(self.cfg, **changes)
            try:
                save_user(self.user_file, new)
            except OSError as e:
                return SetParametersResult(successful=False, reason=f"cannot save {self.user_file}: {e}")
            port_changed = new["port"] != self.cfg["port"]
            self.cfg = new
            self.file_error = ""
            if "front" in changes:
                self._new_mount()
            if port_changed and self.ser is not None:
                self.ser.close()
                self.ser, self.next_try = None, 0.0          # the reader opens the new port
        return SetParametersResult(successful=True)

    def _new_mount(self):
        """A new levelling or front: keep the heading where it was, and start the rates afresh."""
        old = self.mount
        self.mount = Mount(self.cfg["level"], self.cfg["front"])
        if self.last_chip is not None and self.yaw0 is not None:
            c = self.last_chip
            self.yaw0 += _wrap(self.mount.to_r2(c.yaw, c.pitch, c.roll)[0] - old.to_r2(c.yaw, c.pitch, c.roll)[0])
        self.prev = None

    # ---- services ----
    def _level_here(self, _req, res):
        with self.lock:
            lv, why = level_from(self.stats.last_second(time.monotonic()))
            if lv is None:
                res.success, res.message = False, why
                return res
            try:
                save_user(self.user_file, dict(self.cfg, level=lv))
            except OSError as e:
                res.success, res.message = False, f"cannot save {self.user_file}: {e}"
                return res
            self.cfg["level"] = lv
            self._new_mount()
        res.success = True
        res.message = f"Levelled: roll {lv['roll_deg']:.1f}°, pitch {lv['pitch_deg']:.1f}° are now 0"
        return res

    def _heading_zero(self, _req, res):
        with self.lock:
            if self.last_r2_yaw is None:
                res.success, res.message = False, "no frames from the IMU (is it connected?)"
                return res
            self.yaw0 = self.last_r2_yaw
        res.success, res.message = True, "Heading 0 is where R2 points now (until the node restarts)"
        return res

    def _forget(self, _req, res):
        with self.lock:
            try:
                save_user(self.user_file, dict(self.cfg, level=None))
            except OSError as e:
                res.success, res.message = False, f"cannot save {self.user_file}: {e}"
                return res
            self.cfg["level"] = None
            self._new_mount()
        res.success, res.message = True, "Calibration forgotten"
        return res

    # ---- the board ----
    def _open(self):
        try:
            import serial
            # pyserial only opens and sets up the port; the reader takes its bytes with os.read
            ser = serial.Serial(self.cfg["port"], self.baud, timeout=0)
        except (OSError, ImportError) as e:      # serial.SerialException is an OSError
            self.get_logger().warning(f"cannot open {self.cfg['port']} ({e}); retrying every "
                                      f"{self.reconnect_sec} s", throttle_duration_sec=60.0)
            return False
        self.ser = ser
        self.parser = RvcParser()
        self.prev, self.yaw0, self.last_at = None, None, time.monotonic()
        self.get_logger().info(f"listening for the BNO085 on {self.cfg['port']} at {self.baud} baud")
        return True

    def _read_loop(self):
        while not self._stop.is_set():
            ser = self.ser
            if ser is None:
                with self.lock:
                    now = time.monotonic()
                    if self.ser is None and now >= self.next_try and not self._open():
                        self.next_try = now + self.reconnect_sec
                if self.ser is None:
                    self._stop.wait(0.1)
                continue
            self._stop.wait(READ_EVERY)
            try:
                fd = ser.fileno()
                data = os.read(fd, 512) if select.select([fd], [], [], 0)[0] else b""
            except (OSError, TypeError, AttributeError, ValueError) as e:   # also: closed under us by a port change
                with self.lock:
                    if self.ser is ser:
                        self.get_logger().error(f"lost {self.cfg['port']}: {e}")
                        self.ser = None
                continue
            if not data:
                continue
            now = time.monotonic()
            with self.lock:
                if self.ser is not ser:
                    continue                     # the port changed while reading: not its bytes
                try:
                    for s in self.parser.feed(data):
                        self.last_at = now
                        self._publish(s, now)
                except Exception:                # noqa: BLE001
                    if self._stop.is_set() or not self.context.ok():
                        return                   # shutting down: it was mid-publish when the context went
                    raise
                if self.parser.bad > self.bad_logged:
                    self.get_logger().warning(f"{self.parser.bad} frames with a wrong checksum so far "
                                              "(baud rate or wiring?)", throttle_duration_sec=10.0)
                    self.bad_logged = self.parser.bad

    def _sim_tick(self):
        now = time.monotonic()
        with self.lock:
            self.last_at = now
            self._publish(sim_sample(now - self.sim_t0, self.sim_i), now)
        self.sim_i += 1

    def _imu_msg(self):
        """The /imu/data message, built once (with its fixed covariances) and refilled for every
        frame: 100 new Imu a second, each with three 9-number arrays checked and copied, was work
        for nothing. Only the reader thread (or the simulation's timer, never both) fills it."""
        msg = getattr(self, "_imu", None)
        if msg is None:
            msg = self._imu = Imu()
            msg.orientation_covariance = ORIENT_COV
            msg.angular_velocity_covariance = RATE_COV
            msg.linear_acceleration_covariance = ACCEL_COV
        return msg

    def _publish(self, s, now):
        self.stats.raw(now, s.roll, s.pitch)
        self.last_chip = s
        y, pitch, roll = self.mount.to_r2(s.yaw, s.pitch, s.roll)
        self.last_r2_yaw = y
        if self.yaw0 is None:
            self.yaw0 = y if self.zero_yaw else 0.0
        sign = -1.0 if self.cfg["invert_yaw"] else 1.0
        yaw = sign * _wrap(y - self.yaw0)
        accel = self.mount.vec(s.accel)
        lin = self.stats.frame(now, pitch, roll, accel)
        if self.cfg["in_use"] and not self.simulate:
            knock = self.impact.step(now, accel)       # gravity in: Impact compares with the last 0.5 s
            if knock is not None:
                self.pub_impact.publish(Float32(data=float(knock)))
                self.get_logger().warning(f"impact: {knock:.1f} m/s² sideways/ahead: R2 hit something")

        msg = self._imu_msg()
        rate = msg.angular_velocity
        if self.prev is not None:
            # time between frames from their index (one per frame), not from when they arrived
            dt = ((s.index - self.prev[0]) % 256) / self.rate_hz
            rate.x = yaw_rate(self.prev[3], roll, dt)
            rate.y = yaw_rate(self.prev[2], pitch, dt)
            rate.z = sign * yaw_rate(self.prev[1], y, dt)
        else:
            rate.x = rate.y = rate.z = 0.0
        self.prev = (s.index, y, pitch, roll)
        if not self.cfg["in_use"]:
            return

        self.frame_n += 1
        if self.frame_n % self.publish_every == 0:
            msg.header.stamp = self.get_clock().now().to_msg()
            msg.header.frame_id = self.frame_id
            o = msg.orientation
            o.x, o.y, o.z, o.w = quaternion(yaw, pitch, roll)
            msg.linear_acceleration.x, msg.linear_acceleration.y, msg.linear_acceleration.z = accel
            self.pub_imu.publish(msg)

        if now - self.tilt_at < TILT_EVERY:
            return
        self.tilt_at = now
        tilt = tilt_deg(pitch, roll)
        self.pub_tilt.publish(Float32(data=tilt))
        if tilt > self.tilt_warn:
            self.get_logger().warning(f"tilted {tilt:.0f} degrees", throttle_duration_sec=2.0)

    def _status(self):
        now = time.monotonic()
        with self.lock:
            age = None if self.last_at is None else now - self.last_at
            reading = self.simulate or self.ser is not None
            connected = age is not None and age <= self.stale_sec and reading
            text = status(
                connected=connected, port="simulated" if self.simulate else self.cfg["port"],
                fps=self.stats.fps(now), bad_frames=self.parser.bad, cfg=self.cfg, last_frame_age=age,
                bump=self.stats.bump(now), simulate=self.simulate, error=self.file_error)
        if reading and not self.simulate and age is not None and age > self.stale_sec:
            self.get_logger().warning(f"no BNO085 frames for {age:.1f} s "
                                      "(P0 to 3V3 for RVC mode? SDA to the Pi's RX?)", throttle_duration_sec=10.0)
        self.pub_status.publish(String(data=text))

    def destroy_node(self):
        self._stop.set()
        if self._reader is not None:
            self._reader.join(timeout=1.0)
        with self.lock:
            if self.ser is not None:
                self.ser.close()
                self.ser = None
        return super().destroy_node()


def main():
    from r2_sensors.spin import run      # the EventsExecutor where this ROS has it
    run(Bno085Node)


if __name__ == "__main__":
    main()
