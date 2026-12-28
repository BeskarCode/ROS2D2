# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The follow node: drives the feet and the dome after the colour marker, with the logic in
follow_core, only while the mode is follow ("Follow a colour", started with the controller); and
the same for the mode come ("Come here": come_core, after the faces of the dome camera); and the
mode gestures (gesture_core: a hand gesture held hold_s does its action once: a MarcDuino command,
a controller combo pressed on the virtual Navs, or Come here to the face beside the hand).

  in   /r2/mode           std_msgs/String            which mode is on (latched)
  in   /marker            std_msgs/String            JSON {seen, bearing, area, cx, cy, t} (color_marker)
  in   /scan              sensor_msgs/LaserScan      the lidar, already cut to what R2 does not hide
  in   /range/<name>      sensor_msgs/Range          each distance sensor of sensors.yaml
  in   /odom              nav_msgs/Odometry          where R2 is, only while one of its modes is on: a step
                                                    down is remembered there for 30 s
  in   /cameras/<come.camera>/faces, camera_info   the faces, only for the camera of modes.yaml come
                                                    (gestures.camera while the mode is gestures)
  in   /cameras/<gestures.camera>/hands  vision_msgs/Detection2DArray  the hands and their gesture
  in   /mega/pads         std_msgs/String            the virtual Navs' state (latched): who drives them
  in   /dome/angle_estimate  std_msgs/Float32        the dome's angle (the faces' bearing is from the body);
                                                    older than 1 s: no faces for come ("no dome angle")
  in   /r2/modes/reload   std_msgs/Empty             re-read modes.yaml and nav.yaml
  out  /foot/cmd_vel      geometry_msgs/Twist        10 Hz while mode == follow; one zero on leaving
  out  /dome/speed_cmd    std_msgs/Int16             DM: units, same
  out  /mega/command      std_msgs/String            sound_lost / sounds.blocked (S1:$..); come: sound_called ...
  out  /follow/state      std_msgs/String            JSON {state, v, w, distance, bearing, stopped_by, floor}, 5 Hz
  out  /come/state        std_msgs/String            JSON {state, why, stare, distance, v, w, stopped_by, floor}, 5 Hz (mode come)
  out  /come/preview      std_msgs/String            JSON {state, stare, need, frontal, face_m}, 5 Hz: Setup ->
                          Cameras' rehearsal of Come here's stare (come_core.StarePreview), only while
                          somebody subscribes and come is not driving; it drives nothing
  out  /gestures/state    std_msgs/String            JSON {state, gesture, held, need, last, why, camera}, 5 Hz
                                                    while the mode is gestures (gesture_core.state_json;
                                                    state "come here" while Come here, called by a
                                                    gesture, drives)
  out  /pad/foot, /pad/dome  std_msgs/String         a combo gesture pressed as the console's Shortcuts do

Parameters: config (nav.yaml), cameras_config (cameras.yaml), dome_config (the dome tracker's
gains, invert too, for the dome in come). sound_on / sound_off of each mode are played by the Mega
bridge when /r2/mode changes, not here.

The ramps are applied by follow_core: what it decides goes out as is.

    ros2 run r2_nav follow
"""

import json
import math
import time
import os

from ament_index_python.packages import get_package_share_directory
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node
from rclpy.serialization import deserialize_message
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
from sensor_msgs.msg import CameraInfo, LaserScan, Range
from std_msgs.msg import Bool, Empty, Float32, Int16, String
from vision_msgs.msg import Detection2DArray

from r2_dome_tracker.dome_tracker_node import cameras_from_config
from r2_nav.bridge_units import BridgeUnits, watch_bridge_units
from r2_nav.come_core import Comer, StarePreview
from r2_nav.come_inputs import faces_for_comer, faces_from_msg, hands_from_msg
from r2_nav.gesture_core import GestureWatch, coming, next_why
from r2_nav.gesture_core import state_json as gesture_state_json
from r2_nav.lidar_gate import LidarGate, motor_policy
from r2_nav.follow_core import Follower
from r2_nav.modes import drives_in, load_modes, modes_path
from r2_nav.pad_press import PadPresser
from r2_nav.nav_core import NavConfigError, config_path, is_lidar, load_nav, stop_json
from r2_nav.shaping import SensorInputs, lidar_pose
from r2_nav.navigator_node import ODOM_STALE, read_pose, read_range
from r2_nav.spin import run
from r2_nav.wander_node import dome_settings
from r2_sensors.config import Reloader, in_use
from r2_sensors.config import config_path as sensors_path
from r2_sensors.latest import Latest


HANDS_LIVE_S = 1.0   # s: hands messages older than this: the camera is not searching gestures (yet)


class FollowNode(Node):
    def __init__(self):
        super().__init__("follow")
        share = get_package_share_directory("r2_nav")
        self.nav_default = os.path.join(share, "config", "nav.yaml")
        self.modes_default = os.path.join(share, "config", "modes.yaml")
        self.declare_parameter("config", self.nav_default)
        self.nav_path = config_path(self.get_parameter("config").value)
        self.nav_cfg, self.follow_cfg, self.come_cfg, self.mtimes = None, None, None, {}
        self.gestures_cfg, self.mode = None, None
        self.hands, self.hands_sub, self.hands_at = [], None, None   # hands_at: when the last hands message came
        self.hands_aspect = 1.0       # the picture's height / width (hand to face distances)
        self.coming_at = 0.0          # when /gestures/state last said "come here"
        self.declare_parameter("cameras_config", os.path.join(
            get_package_share_directory("r2_camera"), "config", "cameras.yaml"))
        self.cams = cameras_from_config(self.get_parameter("cameras_config").value)   # {name: (yaw_deg, hfov_deg)}
        self.faces_sub, self.faces_cam = (), None
        self.faces, self.dome_deg, self.dome_at, self.pic = [], 0.0, None, {}  # pic: camera -> (width, height)
        gains = dome_settings(self.declare_parameter("dome_config", os.path.join(
            get_package_share_directory("r2_dome_tracker"), "config", "dome_tracker.yaml")).value)[0]
        self._load()

        sensors_default = os.path.join(get_package_share_directory("r2_sensors"), "config", "sensors.yaml")
        self.sensors_reloader = Reloader(lambda: sensors_path(sensors_default))
        self.sensors = self.sensors_reloader.poll() or {}
        self.odom_in, self.odom_sub, self.odom = Latest(Odometry, lambda data, _t: read_pose(data)), None, None
        self.follower = Follower(self.follow_cfg, self.nav_cfg, in_use(self.sensors))
        self.comer = Comer(self.come_cfg, self.nav_cfg, in_use(self.sensors), self._come_cam()[1], gains)
        self.units = BridgeUnits()                 # the bridge's calibration, shared by Follow and Come here
        self.follower.units = self.comer.units = self.units
        watch_bridge_units(self, self.units)
        self.preview = StarePreview(self.come_cfg, self.nav_cfg, in_use(self.sensors), self._come_cam()[1])
        self.preview.units = self.units
        self.preview_at = 0.0
        self.watch = GestureWatch(self.gestures_cfg)
        self.pads = None              # /mega/pads
        self.gesture_last, self.gesture_why = "", ""
        self.gate = LidarGate(motor_policy(in_use(self.sensors)))   # with_modes: wait for the lidar to spin up

        self.active = None            # None, or the mode being driven: "follow", "come" or "gestures"
        self.marker = None
        self.inputs = SensorInputs()  # the same inputs as the navigator: filtered as they arrive, lost when silent
        self.range_subs = {}
        self.last_state = 0.0

        latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.pub_cmd = self.create_publisher(Twist, "/foot/cmd_vel", 10)
        self.pub_dome = self.create_publisher(Int16, "/dome/speed_cmd", 10)
        self.pub_sound = self.create_publisher(String, "/mega/command", 10)
        self.pub_state = self.create_publisher(String, "/follow/state", 10)
        self.pub_come = self.create_publisher(String, "/come/state", 10)
        self.pub_preview = self.create_publisher(String, "/come/preview", 10)
        self.pub_gestures = self.create_publisher(String, "/gestures/state", 10)
        pub_pad = {"F": self.create_publisher(String, "/pad/foot", 10),
                   "D": self.create_publisher(String, "/pad/dome", 10)}
        self.presser = PadPresser(lambda pad, data: pub_pad[pad].publish(String(data=data)), lambda: self.pads)
        self.create_subscription(String, "/mega/pads", self._on_pads, latched)
        self.create_timer(0.05, self._tick_presser)   # the virtual Navs at 20 a second
        self.create_subscription(String, "/r2/mode", self._on_mode, latched)
        # the Mega moves the feet only with auto on: that is when the lidar must already be spinning
        self.auto_on = False
        self.create_subscription(Bool, "/r2/auto_mode", lambda m: setattr(self, "auto_on", m.data), latched)
        self.create_subscription(String, "/marker", self._on_marker, 10)
        self.create_subscription(Float32, "/dome/angle_estimate", self._on_dome, 10)
        # raw: the bytes are deserialized only at a tick that uses the lidar (SensorInputs.snapshot)
        self.create_subscription(LaserScan, "/scan", self._on_scan, qos_profile_sensor_data, raw=True)
        self.create_subscription(Empty, "/r2/modes/reload", lambda _m: self._load(), 10)
        self._subscribe_ranges()
        self.create_timer(1.0, self._housekeeping)
        self.create_timer(0.1, self._tick)
        self.get_logger().info(f"follow ready ({self.nav_path}, {modes_path(self.modes_default)})")

    # ---------- configuration ----------
    def _load(self):
        """(Re)read nav.yaml and modes.yaml; a broken file keeps what was working."""
        mpath = modes_path(self.modes_default)
        try:
            nav = load_nav(self.nav_path)
        except (OSError, NavConfigError) as e:
            self.get_logger().error(f"nav.yaml: {e}")
            nav = self.nav_cfg or load_nav(self.nav_default)
        try:
            follow = load_modes(mpath)["follow"]
        except (OSError, ValueError) as e:
            self.get_logger().error(f"modes.yaml: {e}")
            follow = self.follow_cfg or load_modes(self.modes_default)["follow"]
        try:
            come = load_modes(mpath)["come"]
        except (OSError, ValueError):
            come = self.come_cfg or load_modes(self.modes_default)["come"]
        try:
            gestures = load_modes(mpath)["gestures"]
        except (OSError, ValueError):
            gestures = self.gestures_cfg or load_modes(self.modes_default)["gestures"]
        self.nav_cfg, self.follow_cfg, self.come_cfg, self.gestures_cfg = nav, follow, come, gestures
        self.mtimes = {p: self._mtime(p) for p in (self.nav_path, mpath)}
        if hasattr(self, "follower"):
            self.follower.reconfigure(follow_cfg=follow, nav_cfg=nav)
            self.comer.reconfigure(come_cfg=come, nav_cfg=nav)
            self.comer.hfov = self._come_cam()[1]
            self.preview.reconfigure(come_cfg=come, nav_cfg=nav, hfov_deg=self._come_cam()[1])
            self.watch.reconfigure(gestures)
        self._subscribe_faces()

    @staticmethod
    def _mtime(path):
        try:
            return os.path.getmtime(path)
        except OSError:
            return None

    def _housekeeping(self):
        if modes_path(self.modes_default) not in self.mtimes or any(
                self._mtime(p) != t for p, t in self.mtimes.items()):
            self._load()
        sensors = self.sensors_reloader.poll()
        if sensors is not None:
            self.sensors = sensors
            self.follower.reconfigure(sensors=in_use(sensors))
            self.comer.reconfigure(sensors=in_use(sensors))
            self.gate.policy = motor_policy(in_use(sensors))
            self._subscribe_ranges()

    # ---------- inputs ----------
    def _subscribe_ranges(self):
        for name, s in self.sensors.items():
            if is_lidar(s) or name in self.range_subs:
                continue
            self.range_subs[name] = self.create_subscription(
                Range, f"/range/{name}", lambda m, n=name: self._on_range(n, m), qos_profile_sensor_data, raw=True)

    def _subscribe_odom(self):
        """/odom only in the modes this node drives: it remembers a step down where it was."""
        on = drives_in(self.mode, "follow")
        if on and self.odom_sub is None:
            self.odom_sub = self.create_subscription(Odometry, "/odom", lambda b: self.odom_in.put(self._now(), b), 10, raw=True)
        elif not on and self.odom_sub is not None:
            self.destroy_subscription(self.odom_sub)
            self.odom_sub, self.odom = None, None

    def _pose(self, now):
        """(x, y, heading) in odom, or None when /odom is silent."""
        got = self.odom_in.take()
        if got is not None:
            self.odom = got
        return self.odom[1] if self.odom is not None and now - self.odom[0] < ODOM_STALE else None

    def _faces_camera(self):
        """The camera whose faces Come here uses: gestures.camera in gestures, else come.camera."""
        return self.gestures_cfg["camera"] if self.mode == "gestures" else self.come_cfg["camera"]

    def _come_cam(self):
        """(yaw_deg, hfov_deg) of that camera; a camera cameras.yaml does not know looks straight ahead."""
        return self.cams.get(self._faces_camera(), (0.0, 60.0))

    def _subscribe_faces(self):
        """The faces (and hands) of that camera only (and of the new one if modes.yaml changed it)."""
        cam = self._faces_camera()
        if cam == self.faces_cam:
            return
        for sub in self.faces_sub:
            self.destroy_subscription(sub)
        if self.hands_sub is not None:
            self.destroy_subscription(self.hands_sub)
        self.hands = []
        self.hands_sub = self.create_subscription(Detection2DArray, f"/cameras/{cam}/hands", self._on_hands, 10)
        if hasattr(self, "comer"):
            self.comer.hfov = self.cams.get(cam, (0.0, 60.0))[1]
        info_qos = QoSProfile(reliability=ReliabilityPolicy.BEST_EFFORT, history=HistoryPolicy.KEEP_LAST, depth=1)
        self.faces_cam, self.faces = cam, []
        self.faces_sub = (
            self.create_subscription(Detection2DArray, f"/cameras/{cam}/faces", self._on_faces, 10),
            self.create_subscription(CameraInfo, f"/cameras/{cam}/camera_info",
                                     lambda m, c=cam: self.pic.__setitem__(c, (m.width, m.height)), info_qos))
        if cam not in self.cams:
            self.get_logger().warning(f"camera {cam} is not in cameras.yaml: taken as looking straight ahead")

    def _on_faces(self, m):
        yaw, hfov = self._come_cam()
        w, h = self.pic.get(self.faces_cam, (0, 0))
        self.faces = faces_from_msg(m, self._now(), w, h, yaw, hfov, self.dome_deg)

    def _on_hands(self, m):
        w, h = self.pic.get(self.faces_cam, (0, 0))
        self.hands_at = self._now()   # the camera is in its gestures search (even with no hand)
        self.hands = hands_from_msg(m, self.hands_at, w, h)
        if w and h:
            self.hands_aspect = h / w

    def _on_pads(self, m):
        try:
            self.pads = json.loads(m.data)
        except ValueError:
            pass

    def _on_dome(self, m):
        self.dome_deg, self.dome_at = m.data, self._now()

    def _now(self):
        # the ROS clock is the system's (no node uses sim time): the same number, without a Time object
        return time.time()

    def _on_mode(self, m):
        self.mode = m.data
        self._subscribe_odom()
        self._subscribe_faces()                   # into / out of gestures: its camera's faces and hands
        if self.active and self.mode != self.active:
            # leaving follow or come (or follow <-> come): the zeros now, before the next mode's first
            # command (not at our next tick); the tick then starts the new one from rest
            self.active = None
            self._stop_outputs()

    def _on_marker(self, m):
        try:
            d = json.loads(m.data)
        except ValueError:
            return
        if isinstance(d, dict):
            self.marker = d

    def _on_scan(self, m):
        lidar = next((s for s in self.sensors.values() if is_lidar(s)), None)
        if lidar is not None and not lidar.get("enabled", True):
            self.inputs.scan = None       # the lidar is ignored: as if there were none
            return
        now = self._now()
        self.inputs.on_scan_msg(now, lambda: deserialize_message(m, LaserScan), lidar_pose(lidar))   # at the tick, if needed
        self.gate.on_scan(now)

    def _on_range(self, name, m):
        # raw: only range, min and max read from the bytes (r2_sensors.cdr), not the whole message
        r, rmin, rmax = read_range(m)
        seen = math.isfinite(r) and rmin <= r <= rmax
        self.inputs.on_range(name, self._now(), r if seen else None, self.nav_cfg["filter"])

    # ---------- the 10 Hz loop ----------
    def on_exit(self):
        """On the way out (r2_sensors.spin.run): stop what it was driving."""
        if self.active:
            self._stop_outputs()

    def _stop_outputs(self):
        self.pub_cmd.publish(Twist())
        self.pub_dome.publish(Int16(data=0))

    def _tick(self):
        self._tick_preview()
        if not drives_in(self.mode, "follow"):
            self.gate.update(self._now(), False)
            if self.active:                       # leaving follow / come: one zero of each, then silence
                self.active = None
                self._stop_outputs()
            self.inputs.disarm()
            return
        if self.active != self.mode:              # entering: start from rest, with nothing stale
            self.active = self.mode
            self.marker, self.faces = None, []
            self.hands, self.hands_at = [], None
            if self.active in ("come", "gestures"):
                self.comer.start(self._now())
                self.watch.reset(self._now(), armed=False)   # a gesture already held does not fire
                self.gesture_last, self.gesture_why = "", ""
            else:
                self.follower = Follower(self.follow_cfg, self.nav_cfg, in_use(self.sensors))
                self.follower.units = self.units
                self.follower.start(self._now())
            self.inputs.arm(self._now())

        # armed when follow is on AND auto is on (follow can be chosen long before PS+L2)
        self.gate.update(self._now(), self.auto_on)
        if not self.gate.ready(self._now()):         # the lidar is spinning up: hold still (<= 5 s)
            return

        now = self._now()
        snap = self.inputs.snapshot(now, next((n for n, s in self.sensors.items() if is_lidar(s)), None), self._pose(now))
        if self.active == "come":
            self._tick_come(now, snap)
            return
        if self.active == "gestures":
            self._tick_gestures(now, snap)
            return
        d = self.follower.step(now, self.marker, snap.scan_xy, snap.ranges, lost=snap.lost, pose=self._pose(now))

        t = Twist()
        t.linear.x, t.angular.z = max(0.0, d.v), d.w         # never backwards
        self.pub_cmd.publish(t)
        self.pub_dome.publish(Int16(data=int(d.dome)))
        for ev in d.events:
            cmd = {"lost": self.follow_cfg.get("sound_lost", ""),
                   "blocked": self.nav_cfg["sounds"].get("blocked", "")}.get(ev, "")
            if cmd:
                self.pub_sound.publish(String(data=cmd))
        if now - self.last_state >= 0.2:
            self.last_state = now
            m = self.marker if self.marker and self.marker.get("seen") else None
            bearing = None if m is None else m.get("bearing")
            dist = None if m is None else self.follower._distance(bearing, m.get("area"), snap.scan_xy)
            self.pub_state.publish(String(data=json.dumps({
                "state": d.state, "v": round(d.v, 3), "w": round(d.w, 3),
                "distance": None if dist is None else round(dist, 2),
                "bearing": None if bearing is None else round(bearing, 3), **stop_json(d)})))

    def _tick_preview(self):
        """Setup -> Cameras' rehearsal of the stare: only while somebody looks and neither come nor
        gestures runs (in gestures the stare calls nobody: its own line says what it sees)."""
        if self.active in ("come", "gestures") or self.pub_preview.get_subscription_count() == 0:
            return
        now = self._now()
        faces, why = faces_for_comer(self.faces, self.dome_at, now)
        s = self.preview.step(now, faces, self.dome_deg)
        if why:
            s["state"] = why                    # "no dome angle": the faces cannot be placed
        if now - self.preview_at >= 0.2:
            self.preview_at = now
            s["camera"] = self.come_cfg.get("camera")
            self.pub_preview.publish(String(data=json.dumps(s)))

    def _tick_gestures(self, now, snap):
        """Gestures: listen for a gesture; Come here (by gesture) drives until it is back in waiting."""
        if self.comer.state != "waiting":
            self._tick_come(now, snap)
            if self.comer.state == "waiting":       # arrived (and back) or lost: listen again, hand down first
                self.watch.reset(now, armed=False)
            elif now - self.coming_at >= 0.2:
                self.coming_at = now
                self.pub_gestures.publish(String(data=gesture_state_json(
                    coming(self.gestures_cfg), self.gesture_last, self.gesture_why, self.gestures_cfg["camera"])))
            return
        faces, why = faces_for_comer(self.faces, self.dome_at, now)
        live = self.hands_at is not None and now - self.hands_at <= HANDS_LIVE_S
        out = self.watch.step(now, self.hands, faces, live=live, aspect=self.hands_aspect)
        self.gesture_why = next_why(self.gesture_why, out["state"])
        self.pub_cmd.publish(Twist())              # still, like the other modes between moves
        self.pub_dome.publish(Int16(data=0))
        if out["fire"]:
            self._do_gesture(now, out["fire"])
        if why and out["state"] == "no face":
            out["state"] = why                      # "no dome angle": the faces cannot be placed
        if now - self.last_state >= 0.2:
            self.last_state = now
            self.pub_gestures.publish(String(data=gesture_state_json(out, self.gesture_last, self.gesture_why,
                                                                     self.gestures_cfg["camera"])))

    def _tick_presser(self):
        if self.presser.tick(self._now()) == "cut":       # the Mega: PAD CUT (the real Nav was used)
            self.get_logger().warning(f"gesture {self.gesture_last}: cut, the real Nav was used")
            self.gesture_last, self.gesture_why = "", "cut: the real Nav was used"

    def _do_gesture(self, now, fire):
        kind, arg = fire["action"], fire["arg"]
        what = f"{fire['gesture']} -> {kind}{':' + arg if arg else ''}"
        if kind == "combo":
            res = self.presser.press(arg, now)
            if res != "ok":
                self.gesture_why = {"busy": "pad busy", "no pad": "no virtual Navs (Mega firmware)",
                                    "no controller": "no controller on that Nav"}.get(res, res)
                self.get_logger().warning(f"gesture {what}: {self.gesture_why}")
                return
        sound = self.gestures_cfg.get("sound_recognized", "")
        if sound:
            self.pub_sound.publish(String(data=sound))
        if kind == "md":
            self.pub_sound.publish(String(data=arg))
        elif kind == "come":
            self.comer.call(now, fire["face"])
        self.gesture_last, self.gesture_why = what, ""
        self.get_logger().info(f"gesture {what}")

    def _tick_come(self, now, snap):
        faces, why = faces_for_comer(self.faces, self.dome_at, now)
        d = self.comer.step(now, faces, self.dome_deg, snap.scan_xy, snap.ranges, lost=snap.lost, pose=self._pose(now))
        d.why = why if why and d.why in ("", "no face") else d.why
        t = Twist()
        t.linear.x, t.angular.z = max(0.0, d.v), d.w         # never backwards
        self.pub_cmd.publish(t)
        self.pub_dome.publish(Int16(data=int(d.dome)))
        cmd = self.come_cfg.get(d.sound, "") if d.sound else ""
        if cmd:
            self.pub_sound.publish(String(data=cmd))
        if now - self.last_state >= 0.2:
            self.last_state = now
            self.pub_come.publish(String(data=json.dumps({
                "state": d.state, "why": d.why, "stare": round(d.stare, 2),
                "distance": None if d.distance is None else round(d.distance, 2),
                "v": round(d.v, 3), "w": round(d.w, 3), **stop_json(d)})))


def main():
    run(FollowNode)


if __name__ == "__main__":
    main()
