# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""R2 Mega bridge: the only node that talks to the ShadowMD Arduino Mega.

Everything else in ROS publishes what it wants; this node turns it into ShadowMD's
serial commands (see protocol.py). Safety stays on the Mega: the controller always
wins, the feet and the dome stop if the commands stop, and only the controller can
switch the autonomous mode (PS + L2 on the foot Nav) or face tracking (PS + L2 on the
dome Nav) on. The two are independent.

Topics:
  in   /dome/speed_cmd        std_msgs/Int16      dome speed (DM: units); sent ~15 times a second, passed on while
                                                  face tracking or an automatic mode is on (as the firmware takes it)
                                                  while turning and with face tracking on; at 0
                                                  or when it goes stale, one stop and silence
  in   /foot/cmd_vel          geometry_msgs/Twist linear.x m/s, angular.z rad/s; same rules,
                                                  converted with the calibration parameters
  in   /imu/impact            std_msgs/Float32    R2 hit something (the IMU): the autonomous mode off at once
  in   /odom_rf2o             nav_msgs/Odometry   the lidar's odometry: the drive's speed loop; faster than asked = runaway
  in   /imu/data              sensor_msgs/Imu     its turn rate: the turn's speed loop
  in   /foot/calibrate_units  std_msgs/Int16MultiArray  [drive, turn] Sabertooth units from foot_calibrate;
                                                  ahead of /foot/cmd_vel while fresh, capped at 40
  in   /mega/command          std_msgs/String     MD:/S1:/S3: commands (sounds, panels, lights...)
  out  /mega/connected        std_msgs/Bool       serial port open or not
  out  /mega/log              std_msgs/String     every line the Mega prints
  out  /foot/loop             std_msgs/String     what the speed and turn loops did, JSON {"want", "seen",
                                                  "drive_u", "drive", "w_want", "gyro", "turn_u", "turn",
                                                  "warning"}, 5 a second while a mode is on, and each
                                                  loop warning (no odometry, no IMU, stuck, runaway...)
  out  /mega/tx               std_msgs/String     every line sent to the Mega; "(not sent) ..." when
                                                  the port is closed
  out  /r2/auto_mode          std_msgs/Bool       autonomous mode on or off (latched)
  out  /r2/mode               std_msgs/String     which mode is on (goto|forward|patrol|follow|free|come), "" when
                                                  off (latched)
  in   /r2/modes/reload       std_msgs/Empty      re-read modes.yaml and send the combo bindings
  out  /r2/auto_mode/reason   std_msgs/String     why it went off: boot, button, stick,
                                                  controller, pi or disconnected (latched)
  out  /r2/track_mode         std_msgs/Bool       face tracking on or off (latched)
  out  /r2/track_mode/reason  std_msgs/String     why it went off: boot, button, controller,
                                                  pi or disconnected (latched)
  in   /pad/foot, /pad/dome   std_msgs/String     the console's virtual Navs (Remote window, phone view),
                                                  JSON {"id", "buttons", "x", "y"}: sent as ROS:PAD, the
                                                  newest of each at most 25 a second, never repeated (if
                                                  the console goes quiet, so does this; the Mega lets go).
                                                  The sticks are kept within remote.yaml's
                                                  stick_limit_pct (20 % by default), and only one page
                                                  (id) drives them at a time: another is ignored until
                                                  the owner has been quiet for 1 s
  in   /r2/remote/reload      std_msgs/Empty      re-read remote.yaml (saved from Setup -> Modes)
  in   /pad/xbox              std_msgs/String     the same for a Mega with padawan360: the console's virtual Xbox 360
                                                  controller, JSON {"id", "buttons", "x", "y", "rx", "ry"}
  out  /mega/pads             std_msgs/String     JSON {"F", "D": real|virtual|none, "supported": bool|null,
                                                  "X": the Xbox controller (padawan360), "firmware":
                                                  "shadow"|"padawan360"|null (not known yet),
                                                  "mega": bool, "owner": id|null, "limit": pct,
                                                  "cut": {"F", "D": how many virtual presses the real
                                                  Nav cut ("PAD CUT F|D")}} (latched)
Services:
  /r2/auto_mode/disable       std_srvs/Trigger    switch the autonomous mode off
  /r2/track_mode/disable      std_srvs/Trigger    switch face tracking off
"""

import json
import math
import os
import threading
import time

import rclpy
from ament_index_python.packages import get_package_share_directory
import serial
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import DurabilityPolicy, QoSProfile
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from sensor_msgs.msg import Imu
from std_msgs.msg import Bool, Empty, Float32, Int16, Int16MultiArray, String
from std_srvs.srv import Trigger

from r2_nav.drive_store import BRIDGE as DRIVE_VALUES, DRIVE_FILE, read_calibrated, read_drive
from r2_nav.modes import bindings, combos_of, load_modes, modes_path
from r2_shadow_bridge.remote_cfg import USER_REMOTE, PadOwner, limit_stick, load_remote
from r2_shadow_bridge.protocol import (auto_transition, bind_lines, command_allowed, dome_allowed, dome_line, dome_tick, foot_source, foot_tick, impact_lines,
                                       is_auto_off_error, is_error, lines_for_mega_line,
                                       pad_line, parse_auto_line, parse_bind_reply, bind_log_line, BindWatch, BootGate, loop_json, SpeedLoop, SpeedWatch, TURN_PUSHES, creep_hold, turn_ask, turn_ceiling, parse_pad_report,
                                       parse_pad_cut, parse_xpad_report, xpad_line,
                                       parse_track_line, split_lines, twist_to_units, level_problem)


class MegaBridgeNode(Node):
    def __init__(self, **kwargs):
        super().__init__("mega_bridge", **kwargs)    # kwargs: the tests' parameter_overrides
        p = self.declare_parameter
        p("port", "/dev/r2-mega")
        p("baud", 115200)
        p("open_wait", 3.0)          # the Mega resets when the port opens
        p("boot_timeout", 8.0)       # s to wait for the Mega's boot line before the hello goes anyway
        p("line_gap", 0.01)          # s between the hello's lines: no burst into the Mega's 64-byte buffer
        p("reconnect_sec", 5.0)
        p("rate_hz", 15.0)           # dome and foot commands per second while fresh
        p("cmd_timeout", 0.3)        # a dome command older than this is stale
        p("max_dome_speed", 80)
        p("command_prefixes", ["MD:", "S1:", "S3:"])
        # Feet: no encoders, so these come from measuring the droid (foot_calibrate)
        # and the web console's drive calibration (~/.config/ros2d2/drive.yaml wins over these: _load_drive)
        for name, value in DRIVE_VALUES.items():
            p(name, value)
        p("auto_max_units", 35)      # the most drive an automatic mode may use (the speed loop's ceiling)
        p("auto_push", 25.0)        # rolling: units per m/s still missing, over what keeps it rolling (0 = the old way)
        p("auto_turn_push", 30.0)   # the same for the turn: units per rad/s still missing (0 = the old way)
        p("auto_restart", 0.7)      # after a short stop, start at this much of the power that moved R2 (0 = from 0)
        p("stop_sound", "S1:$11")    # played when the Pi stops a mode (blocked, runaway, impact): as it starts
        p("auto_max_turn_units", 40)  # the most turn an automatic mode may use (30 could not turn it in place)
        p("auto_min_turn", 0.5)      # rad/s: the least turn in place (from standing R2 hardly moves slower)
        p("auto_min_turn_driving", 0.1)  # rad/s: while driving, smaller corrections are dropped
        p("max_linear", 0.4)         # m/s; the Mega has its own, harder limit
        # where the speed loops read R2's real speed: the lidar's odometry and the IMU's turn rate on the
        # droid; the simulator has neither (R2 never moved in it, 2026-12-20): its /odom, turn rate and all
        p("odom_topic", "/odom_rf2o")
        p("turn_rate_from_odom", False)
        p("max_angular", 0.6)        # rad/s
        p("foot_cmd_timeout", 0.3)
        p("modes_config", "")        # modes.yaml; empty = ~/.config/ros2d2 or the installed one

        self.drive_usual = {k: self.param(k) for k in DRIVE_VALUES}     # without a calibration
        self.drive_seen = None
        self.ser = None
        self.lock = threading.Lock()
        self.dome_speed = 0
        self.dome_t = None           # when the last dome command arrived
        self.dome_sent_stop = True
        self.foot = (0, 0)           # Sabertooth units
        self.foot_t = None
        self.calibrate = (0, 0)      # foot_calibrate's units, ahead of /foot/cmd_vel while fresh
        self.calibrate_t = None
        self.speed_watch = SpeedWatch()
        self.asked_mps = 0.0         # the navigation's last forward speed (m/s)
        # the navigation's speed, measured by the lidar
        self.loop = SpeedLoop(max_units=self.param("auto_max_units"), restart=self.param("auto_restart"),
                              push=self.param("auto_push"), lead_s=0.35 if self.param("auto_push") else 0.5,
                              jam_s=1.2, start=self.param("auto_start"))
        # turn by the IMU's gyro; turn_ask sets the least turn. auto_turn_push 0 = the old way (up from 0 at each
        # turn, then up and down: 2026-12-29 1.6 s to start, 42 deg/s, almost standing, and again)
        turn_push = self.param("auto_turn_push")
        self.turn_loop = SpeedLoop(max_units=self.param("auto_max_turn_units"), moving=0.05, up_per_s=20.0,
                                   min_speed=0.0, jam_s=0.9, calm_s=0.15,
                                   **(dict(push=turn_push, lead_s=0.2, start=self.param("auto_turn_start"),
                                           gentle_from=self.param("auto_turn_gentle"), roll=0.8,
                                           brake_from=0.2, restart=self.param("auto_restart"), restart_s=30.0, climb=12.0)
                                      if turn_push else {}))
        self._load_drive()
        self.create_timer(1.0, self._load_drive)
        self.jams_said = 0
        self.turn_sent = 0                   # the last turn units sent in an automatic mode
        self.seen_ok = (-math.inf, 0.0)      # (time, m/s): the last speed the lidar's odometry gave
        self.asked_w = 0.0
        self.gyro, self.gyro_t = 0.0, None
        self.imu_status = (None, None)   # the last /imu/status (dict) and /imu/tilt (degrees), each with
        self.imu_tilt = (None, None)     # when it came: no automatic mode starts with the IMU not level
        self.loop_log_t = 0.0
        self.loop_said = None        # the last thing the loop logged (stuck / no odometry), once each
        self.bind_watch = BindWatch()    # the combos again until the Mega confirms them
        self.boot_gate = BootGate(self.param("boot_timeout"))   # nothing to the Mega until it has booted
        self.foot_sent_stop = True
        self.auto_on = False
        self.auto_reason = None
        self.track_on = False
        self.track_reason = None
        self.mode = ""               # which mode is on ("" = none)
        self.modes = None            # modes.yaml, None while it is broken or unread
        self.bindings = {}

        latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.pub_connected = self.create_publisher(Bool, "/mega/connected", latched)
        self.pub_log = self.create_publisher(String, "/mega/log", 50)
        self.pub_tx = self.create_publisher(String, "/mega/tx", 50)
        self.pub_loop = self.create_publisher(String, "/foot/loop", 10)   # the loops, 5 a second in a mode (run history)
        self.pub_auto = self.create_publisher(Bool, "/r2/auto_mode", latched)
        self.pub_auto_reason = self.create_publisher(String, "/r2/auto_mode/reason", latched)
        self.pub_mode = self.create_publisher(String, "/r2/mode", latched)
        self.pub_track = self.create_publisher(Bool, "/r2/track_mode", latched)
        self.pub_track_reason = self.create_publisher(String, "/r2/track_mode/reason", latched)
        self.create_subscription(Int16, "/dome/speed_cmd", self._on_dome, 10)
        self.create_subscription(Twist, "/foot/cmd_vel", self._on_foot, 10)
        self.create_subscription(Int16MultiArray, "/foot/calibrate_units", self._on_calibrate, 10)
        self.create_subscription(Float32, "/imu/impact", self._on_impact, 10)
        self.create_subscription(Odometry, self.param("odom_topic"), self._on_odom, 10)
        if not self.param("turn_rate_from_odom"):
            self.create_subscription(Imu, "/imu/data", self._on_imu, 10)
            # not in the simulator: the IMU there is the real board, which may lie anyhow on the bench
            self.create_subscription(String, "/imu/status", self._on_imu_status, 10)
            self.create_subscription(Float32, "/imu/tilt", self._on_imu_tilt, 10)
        self.create_subscription(String, "/mega/command", self._on_command, 10)
        self.create_subscription(Empty, "/r2/modes/reload", lambda _m: self._send_bindings(fresh=True), 10)
        # virtual Navs (X: padawan360's Xbox controller): only the newest packet of each counts (depth 1), sent by _pad_tick
        self.pad_pending = {"F": None, "D": None, "X": None}
        self.remote = load_remote(USER_REMOTE)
        self.pad_owner = PadOwner(hold_s=1.0)
        self.pads = {"F": "none", "D": "none", "X": "none", "firmware": None, "supported": None, "mega": False, "owner": None,
                     "limit": self.remote["stick_limit_pct"], "cut": {"F": 0, "D": 0}}
        self.pad_asked_at = 0.0
        self.pub_pads = self.create_publisher(String, "/mega/pads", latched)
        self.create_subscription(String, "/pad/foot", lambda m: self._on_pad("F", m), 1)
        self.create_subscription(String, "/pad/dome", lambda m: self._on_pad("D", m), 1)
        self.create_subscription(String, "/pad/xbox", lambda m: self._on_pad("X", m), 1)
        self.create_subscription(Empty, "/r2/remote/reload", lambda _m: self._load_remote(), 10)
        self.create_timer(0.04, self._pad_tick)
        self.create_service(Trigger, "/r2/auto_mode/disable", self._on_disable)
        self.create_service(Trigger, "/r2/track_mode/disable", self._on_track_disable)
        self.create_timer(1.0 / self.get_parameter("rate_hz").value, self._tick)

        self.pub_connected.publish(Bool(data=False))
        self.pub_mode.publish(String(data=""))
        self._set_auto(False, "boot")
        self._set_track(False, "boot")
        self.reopen_at = 0.0             # the port may be opened again from then (monotonic s)
        self._stop = threading.Event()
        self._reader = threading.Thread(target=self._read_loop, daemon=True)
        self._reader.start()

    def param(self, name):
        return self.get_parameter(name).value

    def _load_drive(self):
        """The drive calibration's values, when the file changes and no mode is driving: set as this node's
        parameters, where the navigation reads them too (bridge_units). Not in the simulator: they are
        the real droid's."""
        if self.param("turn_rate_from_odom") or getattr(self, "auto_on", False):
            return
        try:
            seen = os.stat(DRIVE_FILE).st_mtime_ns
        except OSError:
            seen = None
        if seen == self.drive_seen:
            return
        self.drive_seen, own = seen, read_drive(DRIVE_FILE)
        self.set_parameters([Parameter(k, value=float(own.get(k, v))) for k, v in self.drive_usual.items()])
        self.loop.start = self.param("auto_start")
        if self.param("auto_turn_push"):
            self.turn_loop.start, self.turn_loop.gentle_from = self.param("auto_turn_start"), self.param("auto_turn_gentle")
        self.get_logger().info(f"drive calibration: {own or 'none, the usual values'}")

    # --- serial port -------------------------------------------------------------------

    def _connect(self):
        port = self.param("port")
        try:
            # write_timeout: a stuck port must not hold the lock (and the whole node) on a write
            ser = serial.Serial(port, self.param("baud"), timeout=0.1, write_timeout=0.5)
        except (serial.SerialException, OSError) as e:
            self.get_logger().warning(f"no Mega on {port} ({e}); retrying every "
                                   f"{self.param('reconnect_sec')} s", throttle_duration_sec=60.0)
            return False
        self.get_logger().info(f"opened {port}; waiting {self.param('open_wait')} s for the Mega to boot")
        time.sleep(self.param("open_wait"))
        ser.reset_input_buffer()
        with self.lock:
            self.ser = ser
        self.pub_connected.publish(Bool(data=True))
        # The Mega has just restarted (the port opening resets it): both modes are off
        self._set_auto(False, "boot")
        self._set_track(False, "boot")
        self._set_pads(F="none", D="none", X="none", firmware=None, supported=None, mega=True)
        # The hello waits for the Mega's boot line (_on_line) or boot_timeout (_tick): sent while it
        # boots it overran its buffer and the binding arrived cut (2026-12-24, "ERR unknown mode")
        self.boot_gate.opened(time.monotonic())
        return True

    def _hello(self):
        """The queries and the combos, once the Mega listens: line by line, line_gap apart."""
        self.boot_gate.release()
        self._write("ROS:AUTO:?\n")
        self._paced()
        self._write("ROS:TRACK:?\n")
        self._paced()
        self._send_bindings(fresh=True)
        self.pad_asked_at = time.monotonic()
        self._write("ROS:PAD:?\n")

    def _paced(self):
        gap = self.param("line_gap")
        if gap > 0:
            time.sleep(gap)

    def _lost(self, why):
        with self.lock:
            if self.ser is None:
                return
            try:
                self.ser.close()
            except OSError:
                pass
            self.ser = None
            # lost by a read or by a write: the reader waits this long before opening it again
            self.reopen_at = time.monotonic() + self.param("reconnect_sec")
        self.pub_connected.publish(Bool(data=False))
        self.pad_pending = {"F": None, "D": None, "X": None}
        self._set_pads(F="none", D="none", X="none", firmware=None, mega=False)
        self._set_auto(False, "disconnected")
        self._set_track(False, "disconnected")
        self.get_logger().error(f"lost the Mega: {why}")

    def _write(self, line, echo=True):
        with self.lock:
            ser = self.ser
            if ser is None:
                if echo:
                    self._echo(f"(not sent) {line}")
                return False
            try:
                ser.write(line.encode("ascii"))
                if echo:
                    self._echo(line)
                return True
            except (serial.SerialException, OSError) as e:
                err = e
        self._echo(f"(not sent) {line}")
        self._lost(err)
        return False

    def _echo(self, line):
        """Show what goes to the Mega on /mega/tx (the web console lists it)."""
        if rclpy.ok():
            self.pub_tx.publish(String(data=line.strip()))

    def _read_loop(self):
        buf = b""
        while not self._stop.is_set():
            ser = self.ser                   # once per turn: a write may drop it meanwhile
            if ser is None:
                wait = self.reopen_at - time.monotonic()
                if wait > 0:                 # opening the port resets the Mega: never in a loop
                    self._stop.wait(min(wait, 0.1))
                    continue
                if not self._connect():
                    self.reopen_at = time.monotonic() + self.param("reconnect_sec")
                buf = b""
                continue
            try:
                # what is there, or wait (up to the timeout) for one byte: read(256) waited for 256
                # bytes or the timeout, holding AUTO OFF / TRACK lines back up to 100 ms
                data = ser.read(ser.in_waiting or 1)
            except (serial.SerialException, OSError, TypeError, AttributeError) as e:
                self._lost(e)                # nothing if a write already dropped it (and set the wait)
                continue
            lines, buf = split_lines(buf, data)
            for raw in lines:
                line = raw.decode("ascii", "replace").strip()
                if not line:
                    continue
                try:
                    self._on_line(line)
                except Exception as e:  # noqa: BLE001 - one bad line must not kill the reader (and the bridge)
                    self.get_logger().error(f"Mega: {line[:60]!r}: {e!r}", throttle_duration_sec=5.0)

    def _on_line(self, line):
        self.pub_log.publish(String(data=line))
        if lines_for_mega_line(line, {}):   # the Mega just booted
            if self.boot_gate.booted():
                self._hello()                # first boot line after opening: the whole hello
            else:
                self._send_bindings(fresh=True)   # it booted again: the combos again, counted afresh
        bind = parse_bind_reply(line)
        if bind is not None:
            self.bind_watch.reply(bind)
            hint = bind_log_line(bind)
            if hint:
                self.get_logger().error(hint)
                self.pub_log.publish(String(data=hint))   # the console's Mega log shows what to do
            return
        auto = parse_auto_line(line)
        if auto is not None:
            self._set_auto(*auto)
            return
        track = parse_track_line(line)
        if track is not None:
            self._set_track(*track)
            return
        pads = parse_pad_report(line)
        if pads is not None:
            self._set_pads(supported=True, firmware="shadow", **pads)
            return
        xpad = parse_xpad_report(line)
        if xpad is not None:
            news = self.pads["firmware"] != "padawan360"
            self._set_pads(supported=True, firmware="padawan360", X=xpad)
            if news:                          # its combinations have other names: now they can go
                self.get_logger().info("the Mega runs padawan360")
                self._send_bindings(fresh=True)
            return
        cut = parse_pad_cut(line)
        if cut is not None:
            self._set_pads(cut={**self.pads["cut"], cut: self.pads["cut"][cut] + 1})
            return
        if is_auto_off_error(line) and self.auto_on:
            # We missed an AUTO OFF line: the Mega is the authority. Stop sending
            # and ask why, so /r2/auto_mode/reason is right too.
            self._set_auto(False, "unknown")
            self._write("ROS:AUTO:?\n")
        if is_error(line):
            self.get_logger().warning(f"Mega: {line}")

    # --- virtual Navs (the console's Remote window) -----------------------------------------

    def _load_remote(self):
        self.remote = load_remote(USER_REMOTE)
        self.get_logger().info(f"remote.yaml: virtual Nav sticks limited to {self.remote['stick_limit_pct']} %")
        self._set_pads(limit=self.remote["stick_limit_pct"])

    def _on_pad(self, pad, msg):
        try:
            d = json.loads(msg.data)
            buttons = int(d["buttons"])
            client = str(d.get("id") or "anon")
        except (ValueError, KeyError, TypeError, AttributeError):
            self.get_logger().warning(f"bad /pad message: {msg.data[:80]}", throttle_duration_sec=10.0)
            return
        if not self.pad_owner.accept(client, time.monotonic()):
            return                                          # another page drives the virtual Navs
        pct = self.remote["stick_limit_pct"]
        axes = ("x", "y", "rx", "ry") if pad == "X" else ("x", "y")
        self.pad_pending[pad] = (buttons, *(limit_stick(d.get(a), pct) for a in axes))
        if self.pads.get("owner") != client:
            self._set_pads(owner=client)

    def _pad_tick(self):
        """Send the newest packet of each Nav once (never repeated), at most 25 a second each.
        Firmware with no virtual Nav does not answer ROS:PAD:? : after 3 s it says so."""
        if (self.pads["supported"] is None and self.ser is not None and not self.boot_gate.waiting
                and time.monotonic() - self.pad_asked_at > 3.0):
            self._set_pads(supported=False)
        if self.pad_owner.expire(time.monotonic()):
            self._set_pads(owner=None)                     # the page that drove went quiet: free
        for pad in ("F", "D", "X"):
            p = self.pad_pending[pad]
            if p is None:
                continue
            self.pad_pending[pad] = None
            if self.pads["supported"] is False:
                continue
            if (pad == "X") != (self.pads["firmware"] == "padawan360"):
                continue                                   # not this firmware's controller
            self._write(xpad_line(*p) if pad == "X" else pad_line(pad, *p), echo=False)     # 20 a second: kept out of /mega/tx

    def _set_pads(self, **kw):
        new = {**self.pads, **kw}
        if new != self.pads or kw.get("mega") is not None:
            self.pads = new
            self.pub_pads.publish(String(data=json.dumps(self.pads)))

    # --- modes ---------------------------------------------------------------------------

    def _load_modes(self):
        """Read modes.yaml; on any problem log it and keep what we had. Never raises: it runs
        in the serial reader thread."""
        try:
            default = os.path.join(get_package_share_directory("r2_nav"), "config", "modes.yaml")
            path = self.param("modes_config") or modes_path(default)
            modes = load_modes(path)
            known = combos_of(self.pads["firmware"])
            binds = {c: m for c, m in bindings(modes).items() if c in known}
        except Exception as e:  # noqa: BLE001 - OSError, ModesConfigError, bad encoding, no package...
            self.get_logger().error(f"modes.yaml: {e} (the Mega keeps the bindings it had)")
            return False
        self.modes, self.bindings = modes, binds
        return True

    def _send_bindings(self, fresh=False):
        """The combos to the Mega, watched until it confirms them. fresh: a new start (the Mega booted,
        the port opened, modes reloaded): the tries count again and refused combos get another chance."""
        if not self._load_modes():
            return
        # before the lines: the Mega answers each in milliseconds, while the next waits its turn (2027-01-01: the
        # answers came first, none counted, and "did not confirm" was said of combos that worked)
        self.bind_watch.sent(time.monotonic(), self.bindings, fresh=fresh)
        for line in bind_lines(self.bindings):
            self._write(line)
            self._paced()

    def _mode_sound(self, key, mode):
        cmd = (self.modes or {}).get(mode, {}).get(key, "")
        if cmd and command_allowed(cmd, self.param("command_prefixes")):
            self._write(cmd + "\n")

    # --- commands ----------------------------------------------------------------------

    def _on_dome(self, msg):
        self.dome_speed = msg.data
        self.dome_t = time.monotonic()

    def _on_foot(self, msg):
        self.asked_mps = msg.linear.x if math.isfinite(msg.linear.x) else 0.0
        self.asked_w = msg.angular.z if math.isfinite(msg.angular.z) else 0.0
        self.foot = twist_to_units(msg.linear.x, msg.angular.z,
                                   self.param("drive_units_per_mps"), self.param("turn_units_per_radps"),
                                   self.param("max_linear"), self.param("max_angular"))
        self.foot_t = time.monotonic()

    def _on_calibrate(self, msg):
        if len(msg.data) == 2:
            self.calibrate = (int(msg.data[0]), int(msg.data[1]))
            self.calibrate_t = time.monotonic()

    def _loop_log(self, text):
        if text != self.loop_said:
            self.loop_said = text
            self.get_logger().error(text)
            self._publish_loop_warning(text)

    def _loop_gave_up(self, why):
        """A speed loop gave up: the mode off (it sat in the mode doing nothing otherwise)."""
        self.loop.reset()
        self.turn_loop.reset()
        off = self._stop_auto()
        self.get_logger().error(why + (": autonomous mode off" if off else ""))
        self._publish_loop_warning(why)

    def _not_jammed(self, now):
        """False while the feet rest after a jam. Both loops rest together: with one still pushing, the foot
        that slips goes on slipping. The navigator hears of it in /foot/loop and tries the other way round."""
        loops = (self.loop, self.turn_loop)
        jams = max(x.jams for x in loops)
        if jams > self.jams_said:
            what = "turn" if self.turn_loop.jams >= self.loop.jams else "move"
            text = f"pushing and R2 does not {what} (the feet slip or it is jammed): rest and again, slower ({jams})"
            self.get_logger().warning(text)
            self._publish_loop_warning(text)
        self.jams_said = jams
        rest = [x.rest_until for x in loops if x.resting(now)]
        if not rest:
            return True
        for x in loops:
            if not x.resting(now):
                x.rest(now, max(rest))
        return False

    def _publish_loop_warning(self, text):
        """A loop warning on /foot/loop too, so the run history shows it on its timeline."""
        self.pub_loop.publish(String(data=loop_json(None, None, None, None, None, None, None, None, warning=text)))

    def _stop_sound(self):
        cmd = self.param("stop_sound")
        if cmd and command_allowed(cmd, self.param("command_prefixes")):
            self._write(cmd + "\n")

    def _stop_auto(self):
        """Feet to zero and the autonomous mode off (if it was on): True when a ROS:AUTO:0 went."""
        self.foot, self.foot_t = (0, 0), None
        self.calibrate, self.calibrate_t = (0, 0), None
        lines = impact_lines(self.auto_on)
        for line in lines:
            self._write(line)
        if lines:
            self._stop_sound()
        return bool(lines)

    def _on_impact(self, msg):
        """R2 hit something (the IMU felt the knock): stop. Obstacles rule above everything."""
        off = self._stop_auto()
        self.get_logger().error(f"impact ({msg.data:.1f} m/s²): R2 hit something"
                                + (", autonomous mode off" if off else ""))

    def _on_imu_status(self, msg):
        try:
            status = json.loads(msg.data)
        except ValueError:
            return
        if isinstance(status, dict):
            self.imu_status = (status, time.monotonic())

    def _on_imu_tilt(self, msg):
        self.imu_tilt = (msg.data, time.monotonic())

    def _level_problem(self):
        now = time.monotonic()
        (status, at), (tilt, tilt_at) = self.imu_status, self.imu_tilt
        return level_problem(status, None if at is None else now - at, tilt, None if tilt_at is None else now - tilt_at)

    def _start_problem(self):
        """Why no automatic mode may start, and where to put it right; "" when it may. Not in the simulator."""
        level = self._level_problem()
        if level:
            return f"{level}: level it in Setup → IMU"
        if not self.param("turn_rate_from_odom") and not read_calibrated():
            return "R2 is not calibrated: do it in Setup → Motion → Drive calibration"
        return ""

    def _on_imu(self, msg):
        self.gyro, self.gyro_t = msg.angular_velocity.z, time.monotonic()

    def _on_odom(self, msg):
        p, q = msg.pose.pose.position, msg.pose.pose.orientation
        yaw = math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))
        self.speed_watch.pose(time.monotonic(), p.x, p.y, yaw)
        if self.param("turn_rate_from_odom"):
            self.gyro, self.gyro_t = msg.twist.twist.angular.z, time.monotonic()

    def _on_disable(self, request, response):
        response.success = self._write("ROS:AUTO:0\n")
        response.message = "sent ROS:AUTO:0" if response.success else "Mega not connected"
        return response

    def _on_track_disable(self, request, response):
        response.success = self._write("ROS:TRACK:0\n")
        response.message = "sent ROS:TRACK:0" if response.success else "Mega not connected"
        return response

    def _set_auto(self, on, detail):
        """Publish the autonomous mode, only when it changes. detail: the mode when on, else the reason."""
        old_mode = self.mode
        mode, reason, sound = auto_transition(old_mode, on, detail)
        if (on, reason, mode) == (self.auto_on, self.auto_reason, self.mode):
            return
        changed_on = on != self.auto_on or self.auto_reason is None
        if changed_on:                       # a mode starts (or ends) with no jams from before
            for x in (self.loop, self.turn_loop):
                x.jams, x.rest_until = 0, None
        self.auto_on, self.auto_reason, self.mode = on, reason, mode
        self.pub_mode.publish(String(data=mode))
        self.pub_auto_reason.publish(String(data=reason))
        self.pub_auto.publish(Bool(data=on))
        if changed_on or mode != old_mode:
            self.get_logger().info(f"autonomous mode ON ({mode})" if on else f"autonomous mode OFF ({reason})")
        problem = self._start_problem() if on and changed_on else ""
        if problem:                      # R2 does not start: off again at once, and it says why
            self._stop_auto()
            self.get_logger().error(f"autonomous mode off: {problem}")
            self._publish_loop_warning(problem)
            return
        if sound:
            self._mode_sound(*sound)

    def _set_track(self, on, reason):
        """Publish face tracking, only when it changes."""
        if (on, reason) == (self.track_on, self.track_reason):
            return
        changed_on = on != self.track_on or self.track_reason is None
        self.track_on, self.track_reason = on, reason
        self.pub_track_reason.publish(String(data=reason))
        self.pub_track.publish(Bool(data=on))
        if changed_on:
            self.get_logger().info("face tracking ON" if on else f"face tracking OFF ({reason})")

    def _on_command(self, msg):
        cmd = msg.data.strip()
        if not command_allowed(cmd, self.param("command_prefixes")):
            self.get_logger().warning(f"command not allowed: {cmd!r}")
            return
        if not self._write(cmd + "\n"):
            self.get_logger().warning(f"Mega not connected, dropped: {cmd}")

    def _tick(self):
        if self.ser is not None and self.boot_gate.due(time.monotonic()):
            self.get_logger().warning(f"the Mega printed no boot line in {self.boot_gate.timeout_s:.0f} s: "
                                      "sending the hello anyway")
            self._hello()
        if self.bind_watch.due(time.monotonic()):
            self._send_bindings()
        if self.bind_watch.gave_up(time.monotonic()):
            refused = (f"; it refused {sorted(self.bind_watch.rejected)}: update the Mega firmware"
                       if self.bind_watch.rejected else "")
            self.get_logger().error(f"the Mega did not confirm the combos {sorted(self.bind_watch.pending)}{refused}")
        fresh = self.dome_t is not None and time.monotonic() - self.dome_t < self.param("cmd_timeout")
        line, self.dome_sent_stop = dome_tick(fresh and dome_allowed(self.track_on, self.auto_on), self.dome_speed,
                                              self.dome_sent_stop, self.param("max_dome_speed"))
        if line:
            self._write(line)

        timeout = self.param("foot_cmd_timeout")
        fresh = self.foot_t is not None and time.monotonic() - self.foot_t < timeout
        cal_fresh = self.calibrate_t is not None and time.monotonic() - self.calibrate_t < timeout
        foot, fresh = foot_source(self.calibrate, cal_fresh, self.foot, fresh)
        asked = abs(self.asked_mps) if fresh else 0.0
        if self.auto_on and not cal_fresh and self.speed_watch.runaway(time.monotonic(), asked):
            v = self.speed_watch.speed() or 0.0
            self._stop_auto()
            self.get_logger().error(f"runaway: R2 at {v:.2f} m/s, asked {asked:.2f} (the lidar's odometry): "
                                    "autonomous mode off")
            self._publish_loop_warning(f"runaway: R2 at {v:.2f} m/s, asked {asked:.2f}")
            return
        if not cal_fresh:            # the navigation's speed, held by what the lidar measures; calibration is exact
            want = self.asked_mps if (fresh and self.auto_on) else 0.0
            measured = self.speed_watch.along(0.3)
            if measured is not None:
                self.seen_ok = (time.monotonic(), measured)
            elif time.monotonic() - self.seen_ok[0] <= 0.4:
                measured = self.seen_ok[1]       # two poses came together: the last speed, not a cut of the power
            if want and (measured is None or time.monotonic() - self.speed_watch.poses[-1][0] > 0.5):
                self._loop_log("no lidar odometry: the feet stay still")
                drive = self.loop.step(time.monotonic(), 0.0, 0.0)
            else:
                spinning = self.gyro_t is not None and time.monotonic() - self.gyro_t <= 0.3 and abs(self.gyro) > 0.15
                # pushing to turn a foot slips and R2 creeps back with no turn to see (2027-01-01: a false "drives
                # the other way"). Creeping back turn_ceiling takes the turn off: a sign wrong round still shows
                spinning = spinning or abs(self.turn_sent) >= TURN_PUSHES
                drive = self.loop.step(time.monotonic(), want, measured or 0.0, turning=spinning)
                if self.loop.stuck:
                    return self._loop_gave_up(f"pushing and R2 does not move, {self.loop.jams} tries")
                elif self.loop.wrong_way:
                    return self._loop_gave_up("R2 drives the other way to the one asked (a sign wrong round?)")
                elif drive:
                    self.loop_said = None
            now = time.monotonic()
            w_want = turn_ask(want, self.asked_w if (fresh and self.auto_on) else 0.0,
                              self.loop.min_speed, self.param("auto_min_turn"), self.param("auto_min_turn_driving"))
            if w_want and (self.gyro_t is None or now - self.gyro_t > 0.3):
                self._loop_log("no IMU turn rate (/imu/data): R2 does not turn")
                turn = self.turn_loop.step(now, 0.0, 0.0)
            else:
                turn = self.turn_loop.step(now, w_want, self.gyro, ceiling=turn_ceiling(
                    want, measured, self.param("auto_max_turn_units"), self.loop.min_speed))
                if self.turn_loop.wrong_way:
                    return self._loop_gave_up("R2 turns the other way to the one asked (IMU invert_yaw or Sabertooth sign?)")
                elif self.turn_loop.stuck:
                    return self._loop_gave_up(f"pushing and R2 does not turn, {self.turn_loop.jams} tries")
            if turn and not drive:
                drive = creep_hold(want, w_want, measured, self.param("auto_creep_units"))
            foot = (drive, turn) if self._not_jammed(now) else (0, 0)
            self.turn_sent = foot[1]
            if self.auto_on and now - self.loop_log_t >= 0.2:     # what the loops did, to read back after a run
                self.loop_log_t = now
                self.get_logger().info(f"loop: want {want:+.2f} seen {measured if measured is not None else float('nan'):+.2f} "
                                       f"u {self.loop.u:.1f} drive {drive} | w {w_want:+.2f} gyro {self.gyro:+.2f} "
                                       f"u {self.turn_loop.u:.1f} turn {turn}")
                self.pub_loop.publish(String(data=loop_json(want, measured, self.loop.u, drive, w_want, self.gyro,
                                                            self.turn_loop.u, turn,
                                                            jams=(self.loop.jams, self.turn_loop.jams))))
        line, self.foot_sent_stop = foot_tick(fresh, self.auto_on, *foot, self.foot_sent_stop)
        if line:
            self._write(line)

    def destroy_node(self):
        self._write(dome_line(0, 0))
        if self.auto_on:
            self._write("ROS:FOOT:0,0\n")
        self._stop.set()
        self._reader.join(timeout=2.0)
        if self.ser is not None:
            self.ser.close()
        super().destroy_node()


def main():
    # The EventsExecutor (r2_nav.spin): with ~10 subscriptions and two timers (25 and 15 a second)
    # the default executor rebuilt its wait set in Python on every wake-up, ~20 % of a Pi 4 core
    # even with no Mega plugged in.
    from r2_nav.spin import run
    run(MegaBridgeNode)


if __name__ == "__main__":
    main()
