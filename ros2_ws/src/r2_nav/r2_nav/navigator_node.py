# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The navigator node: drives the feet with the logic in nav_core, only while the autonomous
mode is on (switched on with the controller). Modes it drives: goto (towards /nav/goal),
forward (straight on, searching slowly for a way out when boxed in), and patrol and free (Go
forward's way along the course the wander node gives, at wander.max_speed). Follow a colour has
its own node. With a map (map_nav), goto and Patrol with a route follow the plan's goals instead:
only while map_nav says R2 is localized and the plan keeps coming; otherwise a hard stop (goto) or,
in Patrol, the wander of before. On the nav2 tier (Pi 5, sim) Nav2's velocities come here too: they
drive Go to a point and Patrol only while map_nav says Nav2 is following a plan (nav2_request_allowed),
through the same safety as everything else; this node stays the only way from Nav2 to the feet.

  in   /nav/goal          geometry_msgs/PoseStamped  where to go (frame odom; frame map is map_nav's, ignored here)
  in   /nav/path_goal     std_msgs/String            JSON {x, y, remaining, final} from map_nav: the plan's next goal (odom)
  in   /map_nav/localized std_msgs/Bool              map_nav knows where R2 is on the map (latched, every 0.2 s)
  in   /map_nav/state     std_msgs/String            nav2 tier only: JSON {tier, state, ...}; Nav2 drives while "following"
  in   /nav2/cmd_vel      geometry_msgs/Twist        nav2 tier only: the end of Nav2's chain (TwistStamped: nav2_twist_stamped)
  in   /nav/cancel        std_msgs/Empty             forget the goal; the plan's goals wait for a new goal, route or mode
  in   /nav/route         std_msgs/String            map_nav's route (latched): a new one lets the plan's goals in again
  in   /odom              nav_msgs/Odometry          where R2 is (the simulator, later the odometry)
  in   /odom/quality      std_msgs/String            JSON from dead_reckoning: commands-only odometry or slips -> the lidar checks progress
  in   /foot/loop         std_msgs/String            JSON from the Mega bridge: the feet pushed and R2 did not move -> it tries another way
  in   /scan              sensor_msgs/LaserScan      the lidar, already cut to what R2 does not hide
  in   /range/<name>      sensor_msgs/Range          each distance sensor of sensors.yaml
  in   /r2/auto_mode      std_msgs/Bool              from the Mega bridge (latched)
  in   /wander/heading    std_msgs/Float32           Patrol / Free roam: the course (rad, odom); none for 2 s = stop
  in   /wander/hold       std_msgs/Bool              Patrol / Free roam: true = feet still (looking round, hello)
  in   /r2/mode           std_msgs/String            which mode is on (latched); it drives in goto, forward, patrol, free
  in   /explore/goal      geometry_msgs/PoseStamped  Explore: the explore node's goals (then /nav/goal is not read)
  out  /nav/low_points    std_msgs/String            Explore: JSON [[x, y], ...] odom, what only the distance sensors saw
  out  /foot/cmd_vel      geometry_msgs/Twist        10 Hz (20 Hz on a Pi 5), with acceleration ramps
  out  /mega/command      std_msgs/String            the sound of each event (S1:$..)
  out  /r2/run            std_msgs/String  (latched) the mode on, for how long and how far: {"on", "mode", "s", "m"}
  out  /nav/state         std_msgs/String            JSON for the web console (see nav_core.state_json), at most 10 Hz

Parameters: every key of nav.yaml (sounds as sounds.<event>), changeable live; `config`; `nav2_twist_stamped`
(the launch sets it from nav2_plan.twist_stamped: the type Nav2 publishes on this distro; read at startup only).

    ros2 run r2_nav navigator
"""

import json
import math
import os
import time

from ament_index_python.packages import get_package_share_directory
from geometry_msgs.msg import PoseStamped, Twist, TwistStamped
from nav_msgs.msg import Odometry
from rcl_interfaces.msg import ParameterDescriptor, SetParametersResult
from rclpy.node import Node
from rclpy.serialization import deserialize_message
from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
from sensor_msgs.msg import LaserScan, Range
from std_msgs.msg import Bool, Empty, Float32, String

from r2_nav.bridge_units import watch_bridge_units
from r2_nav.nav2_plan import NAV2_CMD_TOPIC
from r2_nav.profile import nav_settings, nav_tier
from r2_nav.lidar_gate import LidarGate, motor_policy
from r2_nav.modes import WANDER_MODES, goal_wanted, leaves_explore, nav_mode
from r2_nav.nav_core import (PATH_STALE, REACTION_MAX, BLOCKED_MODES, DEFAULTS, EVENTS, RANGES, SOUND, Navigator,
                             NavConfigError, body_error, clamp_param, config_path, course_fresh, declare_explore, declare_wander, explore_param_error, foot_jams, foot_turn, is_lidar,
                             brake_speed, load_nav, nav2_hold_lost, nav2_request_allowed, parse_path_goal, patrol_map_held, state_json, twist_of, wander_param_error)
from r2_nav.run_core import RunNow
from r2_nav.shaping import SensorInputs, lidar_pose, shape
from r2_nav.spin import run
from r2_sensors.cdr import deserialize_or, pose_of, range_of, speed_of
from r2_sensors.latest import Latest
from r2_sensors.config import Reloader, in_use
from r2_sensors.config import config_path as sensors_path

ODOM_STALE = 0.5     # s: odometry older than this is no odometry
LOW_EVERY = 0.5      # s between two /nav/low_points (Explore)
COURSE_STALE = 2.0   # s: no course from the wander node for this long = stop
QUALITY_STALE = 2.0  # s: an older /odom/quality is unknown (no extra progress check)


def read_range(data):
    """(range, min_range, max_range) of a raw sensor_msgs/Range."""
    return deserialize_or(range_of, data, Range, lambda m: (m.range, m.min_range, m.max_range))


def read_pose(data):
    """(x, y, heading) of a raw nav_msgs/Odometry."""
    x, y, qx, qy, qz, qw = deserialize_or(pose_of, data, Odometry, lambda m: (
        m.pose.pose.position.x, m.pose.pose.position.y, m.pose.pose.orientation.x,
        m.pose.pose.orientation.y, m.pose.pose.orientation.z, m.pose.pose.orientation.w))
    return x, y, math.atan2(2 * (qw * qz + qx * qy), 1 - 2 * (qy * qy + qz * qz))


def read_odom(data):
    """(x, y, heading, vx) of a raw nav_msgs/Odometry: the pose and how fast it says R2 goes."""
    return (*read_pose(data), deserialize_or(speed_of, data, Odometry, lambda m: m.twist.twist.linear.x))


STATE_EVERY = 0.1         # s between /nav/state messages (and at once when there is an event)


def hardware_caps():
    """This brain's capabilities (r2_sensors.hardware); {} (the Pi 4's settings, light tier) if it cannot tell."""
    try:
        from r2_sensors.hardware import capabilities, detect_profile
        return capabilities(detect_profile())
    except Exception:                                  # noqa: BLE001 - unknown hardware: the Pi 4's
        return {}


class NavigatorNode(Node):
    def __init__(self):
        super().__init__("navigator")
        default = os.path.join(get_package_share_directory("r2_nav"), "config", "nav.yaml")
        path = config_path(self.declare_parameter("config", default).value)
        try:
            cfg = load_nav(path)
        except (OSError, NavConfigError) as e:
            self.get_logger().error(f"nav.yaml: {e} (using the defaults)")
            cfg = load_nav(default)
        for k, v in cfg.items():
            if k == "sounds":
                for ev in EVENTS:
                    self.declare_parameter(f"sounds.{ev}", v[ev])
            elif k == "wander":
                declare_wander(self, v)
            elif k == "explore":
                declare_explore(self, v)
            elif k in ("map", "body"):
                continue                   # blocks, no ROS parameters: from the file (map_nav reads map)
            elif k == "reaction_s":
                # null (automatic) or a number: its type may change
                self.declare_parameter(k, v, ParameterDescriptor(dynamic_typing=True))
            else:
                self.declare_parameter(k, v)
        self.cfg = cfg
        # not a nav.yaml key: the launch sets it (nav2_plan.twist_stamped), the type Nav2 publishes with
        stamped = self.declare_parameter("nav2_twist_stamped", False).value
        self.add_on_set_parameters_callback(self._on_params)

        sensors_default = os.path.join(get_package_share_directory("r2_sensors"), "config", "sensors.yaml")
        self.sensors_reloader = Reloader(lambda: sensors_path(sensors_default))
        self.sensors = self.sensors_reloader.poll() or {}
        caps = hardware_caps()
        self.hw = nav_settings(caps)
        self.tier = nav_tier(caps, forced=cfg["map"]["tier"])
        self.nav = Navigator(cfg, in_use(self.sensors), self.hw)     # ignored sensors (enabled: false) left out
        self.nav.nav2_tier = self.tier == "nav2"
        watch_bridge_units(self, self.nav.units)           # the speed limits follow foot_calibrate
        self.gate = LidarGate(motor_policy(in_use(self.sensors)))   # with_modes: wait for the lidar to spin up

        self.pose = (0.0, 0.0, 0.0)
        self.seen_v = None          # m/s the odometry measures (/odom twist): the stop brakes from the faster
        self.odom_t = None          # when /odom last arrived
        self.auto_on = False
        self.mode = None            # /r2/mode; None until it arrives (an old bridge never sends it)
        self.inputs = SensorInputs()  # every reading filtered as it arrives; which went silent
        self.range_subs = {}
        self.out = (0.0, 0.0)
        self.last = None
        self.course = None          # (time, rad) of the last /wander/heading
        self.path_goal = None       # (time, parse_path_goal dict) of the last /nav/path_goal
        self.path_goal_new = False  # ...not yet handed to the navigator
        self.hold = False
        self.running = None         # (mode the navigator runs, autonomous on) at the last tick
        self.mn_state = None        # nav2 tier: (time, dict) of the last /map_nav/state

        latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.pub_cmd = self.create_publisher(Twist, "/foot/cmd_vel", 10)
        self.pub_sound = self.create_publisher(String, "/mega/command", 10)
        self.pub_state = self.create_publisher(String, "/nav/state", 10)
        self.pub_low = self.create_publisher(String, "/nav/low_points", 10)
        self.low_t = -math.inf
        for topic in ("/nav/goal", "/explore/goal"):
            self.create_subscription(PoseStamped, topic, lambda m, t=topic: self._on_goal(m, t), 10)
        self.create_subscription(Empty, "/nav/cancel", lambda _m: self.nav.cancel_by_user(), 10)   # also Nav2's request
        self.route_text = None      # the last /nav/route: only a different one is a new route
        self.create_subscription(String, "/nav/route", self._on_route, latched)
        self.create_subscription(String, "/nav/path_goal", self._on_path_goal, 10)
        self.create_subscription(Bool, "/map_nav/localized", lambda m: self.nav.set_localized(self._now(), m.data), latched)
        if self.tier == "nav2":
            # the only way from Nav2 to the feet: a type that differs from the chain's matches nothing, so no
            # request arrives and the navigator stops ("no request"), it never moves
            self.create_subscription(TwistStamped if stamped else Twist, NAV2_CMD_TOPIC,
                                     lambda m: self.nav.set_velocity_request(self._now(), *twist_of(m)), 10)
            self.create_subscription(String, "/map_nav/state", self._on_map_nav_state, 10)
        # /odom comes at 20 Hz: kept raw, deserialized at the 10 Hz tick of a mode that is on
        self.odom_in = Latest(Odometry, lambda data, _t: read_odom(data))
        self.create_subscription(Odometry, "/odom", lambda b: self.odom_in.put(self._now(), b), 10, raw=True)
        # raw: the bytes are deserialized only at a tick that uses the lidar (SensorInputs.snapshot)
        self.create_subscription(LaserScan, "/scan", self._on_scan, qos_profile_sensor_data, raw=True)
        self.run_now = RunNow()
        self.pub_run = self.create_publisher(String, "/r2/run", latched)
        self.create_timer(1.0, self._tell_run)
        self.create_subscription(String, "/r2/mode", self._on_mode, latched)
        self.create_subscription(Float32, "/wander/heading", self._on_course, 10)
        self.create_subscription(Bool, "/wander/hold", self._on_hold, 10)
        self.create_subscription(Bool, "/r2/auto_mode", self._on_auto, latched)
        # how good /odom is (dead_reckoning): with commands-only odometry the lidar checks the progress
        self.quality = None         # (time, {"quality", "slip", ...}) of the last /odom/quality
        self.create_subscription(String, "/odom/quality", self._on_quality, 10)
        self.jams = None            # (time, moving, turning): the feet's jams of the last /foot/loop
        self.create_subscription(String, "/foot/loop", self._on_foot_loop, 10)
        self._subscribe_ranges()
        self.create_timer(1.0, self._reload_sensors)
        self.period = 1.0 / self.hw["rate_hz"]          # 10 Hz on a Pi 4, 20 Hz on a Pi 5 (the profile)
        self.last_state = -math.inf
        self.create_timer(self.period, self._tick)
        self.get_logger().info(f"navigator ready ({path})")

    # ---------- inputs ----------
    def _subscribe_ranges(self):
        for name, s in self.sensors.items():
            if is_lidar(s) or name in self.range_subs:
                continue
            self.range_subs[name] = self.create_subscription(
                Range, f"/range/{name}", lambda m, n=name: self._on_range(n, m), qos_profile_sensor_data, raw=True)

    def _reload_sensors(self):
        sensors = self.sensors_reloader.poll()
        if sensors is not None:
            self.sensors = sensors
            self.nav.reconfigure(sensors=in_use(sensors))
            self.gate.policy = motor_policy(in_use(sensors))
            self._subscribe_ranges()

    def _on_map_nav_state(self, m):
        try:
            s = json.loads(m.data)
        except ValueError:
            return
        if isinstance(s, dict):
            self.mn_state = (self._now(), s)

    def _on_foot_loop(self, m):
        jams = foot_jams(m.data)
        if jams is not None:
            self.jams = (self._now(), *jams)
        self.nav.jam_side = foot_turn(m.data) or self.nav.jam_side      # resting after a jam it says 0: the last way

    def _on_quality(self, m):
        try:
            q = json.loads(m.data)
        except ValueError:
            return
        if isinstance(q, dict):
            self.quality = (self._now(), q)

    def _now(self):
        # the ROS clock is the system's (no node uses sim time): the same number, without a Time object
        return time.time()

    def _on_goal(self, m, topic="/nav/goal"):
        if not goal_wanted(self.mode, topic):
            return
        if topic == "/explore/goal" and not m.header.frame_id:
            self.nav.cancel_by_user()      # Explore withdraws its goal: nor the carrots on their way
            return
        if m.header.frame_id == "map":
            self.nav.allow_plan_goals()    # a new goal on the map: map_nav plans it and sends /nav/path_goal
            return
        # the user's latest goal: in Go to a point an old map goal's carrots no longer drive (map_nav drops it too)
        self.nav.set_odom_goal(m.pose.position.x, m.pose.position.y, goto=nav_mode(self.mode) == "goto")
        self.get_logger().info(f"goal {m.pose.position.x:.2f}, {m.pose.position.y:.2f}")

    def _on_path_goal(self, m):
        g = parse_path_goal(m.data)
        if g is None:
            return
        self.path_goal, self.path_goal_new = (self._now(), g), True
        if nav_mode(self.mode) == "goto":
            self._apply_path_goal()        # goto: at once; Patrol: at the tick, instead of the wander's course

    def _on_route(self, m):
        if m.data != self.route_text:      # the latched copy of the same route is not a new one
            self.route_text = m.data
            self.nav.allow_plan_goals()

    def _apply_path_goal(self):
        t, g = self.path_goal
        self.nav.set_path_goal(t, g["x"], g["y"], g["remaining"], g["final"])
        self.path_goal_new = False

    def _take_odom(self):
        got = self.odom_in.take()
        if got is not None:
            self.odom_t, (x, y, th, self.seen_v) = got
            self.pose = (x, y, th)

    def _tell_run(self, always=False):
        """Once a second while a mode is on, any of them (Follow and Come here too, which drive without this node)."""
        now = self._now()
        if self.run_now.on:
            self._take_odom()
            if self.odom_t is not None and now - self.odom_t < ODOM_STALE:
                self.run_now.at(*self.pose[:2])
        if self.run_now.on or always:
            self.pub_run.publish(String(data=self.run_now.json(now)))

    def _on_mode(self, m):
        if m.data != (self.run_now.name if self.run_now.on else ""):
            self._tell_run()                   # the last stretch of the one that ends
        if self.run_now.mode(m.data, self._now()):
            self._tell_run(always=True)
        before = nav_mode(self.mode)
        if m.data != self.mode:
            self.nav.allow_plan_goals()    # another mode: a cancel or a give-up no longer holds the plan back
        if leaves_explore(self.mode, m.data):
            self.running = None            # both run as goto: entered anew at the next tick
            if nav_mode(m.data) == "goto":
                self.nav.cancel_by_user()  # the old goal's carrots, one in flight too, stay out until a new goal
            else:
                self.nav.cancel()
        self.mode = m.data
        if before is not None and nav_mode(self.mode) is None and self.out != (0.0, 0.0):
            # leaving to another mode: the zero now, before that mode's first command (not at our next tick)
            self.out = (0.0, 0.0)
            self.pub_cmd.publish(Twist())

    def _on_course(self, m):
        if math.isfinite(m.data):
            self.course = (self._now(), m.data)

    def _on_hold(self, m):
        self.hold = m.data

    def _mode_changed(self, mine, auto):
        """Entering a mode with autonomous on: forward sets off along R2's heading; Patrol and Free
        roam wait for the wander node's course; leaving any of them forgets where it was going."""
        before = self.running
        self.running = (mine, auto)
        self.nav.on_mode_change()                   # boxed-in give-ups start from 0 in every mode
        self.nav.clear_request()                    # another mode, or autonomous on / off: Nav2's request goes
        self.nav.wandering = mine in WANDER_MODES
        self.nav.exploring = self.mode == "explore"
        if before is not None and before[0] in ("forward",) + WANDER_MODES and before[1]:
            self.nav.cancel()
        if not auto:
            self.inputs.disarm()
            return
        self.inputs.arm(self._now())                # from now on a lidar that stops scanning is lost
        if mine == "forward":
            self.nav.start_forward(self.pose[2])
        elif mine in WANDER_MODES:
            self.course = None                           # only a course given from now on counts

    def _on_auto(self, m):
        self.auto_on = m.data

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
        self.inputs.on_range(name, self._now(), r if seen else None, self.cfg["filter"])

    def _on_params(self, params):
        cfg = dict(self.cfg)
        cfg["sounds"] = dict(self.cfg["sounds"])
        cfg["wander"] = dict(self.cfg["wander"])
        cfg["explore"] = dict(self.cfg["explore"])
        for p in params:
            if p.name == "config":
                continue
            if p.name.startswith("wander."):
                key = p.name.split(".", 1)[1]
                value = list(p.value) if isinstance(p.value, (list, tuple)) or hasattr(p.value, "tolist") else p.value
                err = wander_param_error(key, value)
                if err:
                    return SetParametersResult(successful=False, reason=err)
                cfg["wander"] = dict(cfg["wander"], **{key: value})
            elif p.name.startswith("explore."):
                key = p.name.split(".", 1)[1]
                err = explore_param_error(key, p.value)
                if err:
                    return SetParametersResult(successful=False, reason=err)
                cfg["explore"][key] = p.value
            elif p.name.startswith("sounds."):
                ev = p.name.split(".", 1)[1]
                if ev not in EVENTS or (p.value and not SOUND.match(str(p.value))):
                    return SetParametersResult(successful=False, reason=f"{p.name}: must be empty or like S1:$11")
                cfg["sounds"][ev] = p.value or ""
            elif p.name in DEFAULTS:
                # out of range is refused (not silently clamped: the parameter would lie)
                if p.name in RANGES and clamp_param(p.name, p.value) != p.value:
                    lo, hi = RANGES[p.name]
                    return SetParametersResult(successful=False, reason=f"{p.name}: must be from {lo} to {hi}")
                if p.name == "reaction_s" and p.value is not None and (
                        isinstance(p.value, bool) or not isinstance(p.value, (int, float))
                        or not 0.0 <= p.value <= REACTION_MAX):
                    return SetParametersResult(successful=False,
                                               reason=f"reaction_s: null (automatic) or from 0 to {REACTION_MAX}")
                if p.name == "on_blocked" and p.value not in BLOCKED_MODES:
                    return SetParametersResult(successful=False, reason=f"on_blocked: one of {', '.join(BLOCKED_MODES)}")
                cfg[p.name] = p.value
        err = body_error(cfg)            # safety_radius and turn_room against half_width
        if err:
            return SetParametersResult(successful=False, reason=err)
        self.cfg = cfg
        self.nav.reconfigure(cfg=cfg)
        return SetParametersResult(successful=True)

    # ---------- the loop (10 Hz, 20 Hz on a Pi 5) ----------
    def _tick(self):
        mine = nav_mode(self.mode)
        if mine is None:
            # another mode (follow...) owns the feet: one zero on the way in, then silence
            if self.out != (0.0, 0.0):
                self.out = (0.0, 0.0)
                self.pub_cmd.publish(Twist())
            self.last = None
            self.nav.request_allowed = False         # Nav2 drives none of the other modes
            self.nav.clear_request()
            self.gate.update(self._now(), False)     # back here later: wait for the lidar again
            if self.running is not None and self.running[0] in ("forward",) + WANDER_MODES:
                self.nav.cancel()
            self.running = None
            return
        now = self._now()
        self._take_odom()
        dt = self.period if self.last is None else max(0.01, min(0.5, now - self.last))
        self.last = now
        lidar_name = next((n for n, s in self.sensors.items() if is_lidar(s)), None)
        odom_ok = self.odom_t is not None and now - self.odom_t < ODOM_STALE
        snap = self.inputs.snapshot(now, lidar_name, self.pose if odom_ok else None)
        scan_xy, ranges, raw, filtered = snap.scan_xy, snap.ranges, snap.raw, snap.ranges
        auto = self.auto_on
        if (mine, auto) != self.running:
            self._mode_changed(mine, auto)
        self.gate.update(now, auto)
        if auto and not self.gate.ready(now):
            auto = False                             # the lidar is spinning up: hold still (<= 5 s)
        mn_t, mn = self.mn_state if self.mn_state is not None else (None, None)
        allowed = self.tier == "nav2" and nav2_request_allowed(now, mine, auto, mn, mn_t)
        # Nav2 was driving and R2 got lost on the map (or map_nav went silent): a hard stop, as the light
        # tier's "localization lost", never Patrol's wander, until map_nav finds R2 or ends / falls back
        held = (not allowed and self.nav.goal_source == "nav2"
                and nav2_hold_lost(now, mn, mn_t, self.nav.localized_at(now)))
        # map_nav holds the route (a cancel, a give-up): Patrol stays still, steer takes no course
        self.nav.map_held = patrol_map_held(now, self.tier, mine, mn, mn_t)
        self.nav.nav2_gate(allowed, held)                # hold, let go of Nav2, or hand it the feet
        waiting = False
        if mine == "patrol" and (allowed or held):
            pass                                         # Patrol on Nav2: its requests drive (or the hold), not the plan nor the wander
        elif mine == "patrol" and auto and self.path_goal is not None and now - self.path_goal[0] <= PATH_STALE:
            if self.path_goal_new:
                self._apply_path_goal()                  # Patrol with a route: the plan's goal, not the wander
        elif mine in WANDER_MODES and auto:
            if course_fresh(self.course, now, COURSE_STALE):
                self.nav.steer(self.course[1], self.hold)
            else:
                self.nav.cancel()                        # no course: stand still until one comes
                waiting = True
        # an /odom/quality older than 2 s (or none, as in the simulator): unknown, no extra check
        q = self.quality[1] if self.quality and now - self.quality[0] <= QUALITY_STALE else {}
        self.nav.odom_quality, self.nav.slip = q.get("quality"), bool(q.get("slip", False))
        self.nav.jams, self.nav.turn_jams = self.jams[1:] if self.jams and now - self.jams[0] <= QUALITY_STALE else (0, 0)
        d = self.nav.step(now, self.pose if odom_ok else None, scan_xy, ranges, auto, speed=brake_speed(self.out[0], self.seen_v), lost=snap.lost)
        if waiting and d.state == "idle":
            d.why = "waiting for the wander node"

        v, w = (0.0, 0.0) if not auto else shape(self.out, d.v, d.w, d.hard_stop, self.cfg, dt, d.no_turn, d.turn_quick)
        self.out = (v, w)
        t = Twist()
        t.linear.x, t.angular.z = v, w
        self.pub_cmd.publish(t)

        for ev in d.events:
            cmd = self.cfg["sounds"].get(ev, "")
            if cmd:
                self.pub_sound.publish(String(data=cmd))
        if self.nav.exploring and auto and now - self.low_t >= LOW_EVERY:
            self.low_t = now
            low = self.nav.low_points(now)
            self.pub_low.publish(String(data=json.dumps([[round(x, 2), round(y, 2)] for x, y in low])))
        d.v, d.w = v, w
        heading = None if d.heading is None else self.pose[2] + d.heading
        ignored = [n for n, s in self.sensors.items() if not s.get("enabled", True)]
        sources = {"odom": None if self.odom_t is None else now - self.odom_t}
        for n, s in self.sensors.items():
            if s.get("enabled", True):
                sources[n] = snap.ages.get(n)
        if d.events or now - self.last_state >= STATE_EVERY - self.period / 2:   # the page needs no more than 10 a second
            self.last_state = now
            self.pub_state.publish(String(data=state_json(d, self.nav.goal, heading, filtered, raw, ignored,
                                                          mode=mine, sources=sources, stamp=time.time(),
                                                          odom_quality=self.nav.odom_quality,
                                                          goal_source=self.nav.goal_source)))


def main():
    run(NavigatorNode)


if __name__ == "__main__":
    main()
