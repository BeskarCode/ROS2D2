# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""map_nav: Go to a point on the map and Patrol along a route. Light tier: A* here, the navigator
drives. Nav2 tier (nav_tier: Pi 5, sim): Nav2's actions navigate_to_pose / follow_waypoints plan and
follow, and Nav2's velocities reach the feet only through the navigator. In a process of its own: a long
plan never holds up the navigator's tick. It gives goals, never velocities; the logic is map_nav_core
(pure), this node only subscribes and converts.

  in   /map               nav_msgs/OccupancyGrid     slam_toolbox's map (latched; may take 20 s on a Pi 4)
  in   /tf                tf2_msgs/TFMessage         only map -> odom (slam_toolbox)
  in   /odom              nav_msgs/Odometry          R2 in odom (raw, read at the tick)
  in   /scan              sensor_msgs/LaserScan      raw, matched against the map twice a second
  in   /nav/goal          geometry_msgs/PoseStamped  frame "map": the goal; any other: drops the map goal
  in   /explore/goal      geometry_msgs/PoseStamped  Explore: the explore node's goals (then /nav/goal is not read)
  in   /nav/low_points    std_msgs/String            Explore: JSON [[x, y], ...] odom, to plan round
  in   /nav/cancel        std_msgs/Empty             forget the goal
  in   /nav/route         std_msgs/String            JSON [[x, y], ...] (map, latched): Patrol's route
  in   /r2/mode, /r2/auto_mode                       which mode, autonomous on
  in   /nav/state         std_msgs/String            the navigator: "arrived" / "gave up" on the plan's goal
  in   /locate/placed     std_msgs/Bool              latched: a person confirmed where R2 is (saved maps only)
  in   /map_nav/cmd       std_msgs/String            JSON {"op": "save", "name": ...} | {"op": "route", "points": [...]}
  out  /nav/path_goal     std_msgs/String            JSON {x, y, remaining, final} in odom, 5 Hz while following (light)
  act  navigate_to_pose   nav2_msgs/NavigateToPose   nav2 tier: Go to a point (bt_navigator)
  act  follow_waypoints   nav2_msgs/FollowWaypoints  nav2 tier: the route, from the point it is on (waypoint_follower)
  out  /map_nav/localized std_msgs/Bool              latched, every tick: R2 is localized on the map
  out  /map_nav/state     std_msgs/String            JSON for the console, every tick (tier: the backend running)
  out  /nav/plan          nav_msgs/Path              the plan (map), for RViz / foxglove
  out  /nav/route         std_msgs/String            a route from /map_nav/cmd, latched, as the console sends one

Parameters: config (nav.yaml, its map block), slam (off/mapping/localize) and map (its name), as launched;
since (s, wall clock): when this map was chosen, an older route is not its own.

    ros2 run r2_nav map_nav
"""
import json
import math
import os
import time

from ament_index_python.packages import get_package_share_directory
from geometry_msgs.msg import PoseStamped
from nav_msgs.msg import OccupancyGrid, Odometry, Path
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
from rclpy.serialization import deserialize_message
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool, Empty, String
from tf2_msgs.msg import TFMessage

from r2_nav.grid_map import GridMap
from r2_nav.localization import LocalizationWatch, match_ratio
from r2_nav.map_nav_core import MapNav
from r2_nav.explore_core import LowThings, Trail, with_robot
from r2_nav.modes import goal_wanted, leaves_explore, nav_mode
from r2_nav.nav_core import DEFAULTS, NavConfigError, config_path, is_lidar, load_nav
from r2_nav.navigator_node import read_pose
from r2_nav.profile import mode_refusal, nav_settings, nav_tier
from r2_nav.route_core import (SERIALIZE_OK, MapStart, SERIALIZE_SERVICE, list_maps, load_route, map_base, map_name_ok,
                               keep_route, parse_route, save_grid, save_route)
from r2_nav.shaping import lidar_pose, scan_points
from r2_nav.slam_plan import _DEFAULT_MAX_LASER_RANGE
from r2_nav.spin import run
from r2_sensors.config import Reloader, in_use
from r2_sensors.config import config_path as sensors_path
from r2_sensors.latest import Latest

TICK_S = 0.2          # 5 Hz
MATCH_S = 0.5         # scan-to-map match at 2 Hz
ODOM_STALE = 0.5      # s: an older /odom is no pose
SAVE_TIMEOUT = 5.0    # s for serialize_map to answer
NOTE_S = 10.0         # s a command's result stays in why
MAPS_EVERY = 5.0      # s between looks at the maps folder
NAV2_START_S = 30.0   # s a refused goal is sent again (Nav2's servers still activating), then it counts as given up
RESEND_S = 1.0        # s between those tries
OLD_ROUTES_S = 4.0    # s from the start of this node, after a change of map, in which a route is an old one
JUST_CHANGED_S = 30.0 # s since the map was chosen: this start is that change, not a respawn
STATUS = {4: "SUCCEEDED", 5: "CANCELED", 6: "ABORTED"}   # action_msgs/GoalStatus: how a Nav2 action ended


def yaw_of_quat(q):
    return math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))


def compose(a, b):
    """Pose b (in a's child frame) in a's parent frame: map->odom (a) with R2 in odom (b) = R2 in map."""
    ax, ay, ath = a
    c, s = math.cos(ath), math.sin(ath)
    return (ax + c * b[0] - s * b[1], ay + s * b[0] + c * b[1], ath + b[2])


def to_child(a, x, y):
    """A map point (x, y) in odom, with map->odom = a."""
    dx, dy = x - a[0], y - a[1]
    c, s = math.cos(a[2]), math.sin(a[2])
    return (c * dx + s * dy, -s * dx + c * dy)


def missed_indices(result):
    """The route indices waypoint_follower did not reach, from a FollowWaypoints result: the only place
    that knows its type. Nav2 1.3.14 (Jazzy): missed_waypoints, MissedWaypoint[] with .index; 1.5.3
    (Lyrical): WaypointStatus[] (to check on the Pi 5: ros2 interface show nav2_msgs/action/FollowWaypoints).
    Elements with .index (or .waypoint_index), or plain integers."""
    out = []
    for m in getattr(result, "missed_waypoints", None) or ():
        if isinstance(m, int):
            out.append(m)
            continue
        i = getattr(m, "index", getattr(m, "waypoint_index", None))
        if i is not None:
            out.append(int(i))
    return tuple(out)


def heading(frm, to):
    """The yaw of a goal at `to` reached from `frm` (0 when they are the same point): Nav2 then does
    not turn on the spot at the end to a made-up heading."""
    dx, dy = to[0] - frm[0], to[1] - frm[1]
    return math.atan2(dy, dx) if math.hypot(dx, dy) > 1e-6 else 0.0


def hardware_caps():
    try:
        from r2_sensors.hardware import capabilities, detect_profile
        return capabilities(detect_profile())
    except Exception:                                  # noqa: BLE001 - unknown hardware: the Pi 4's
        return {}


def match_range(caps):
    """m of scan matched against the map: slam's max_laser_range on this hardware (what the map holds;
    farther walls are not in it and would count as misses)."""
    return float(caps.get("slam_max_laser_range", _DEFAULT_MAX_LASER_RANGE))


def map_cfg(block, caps, goal_tolerance=DEFAULTS["goal_tolerance"]):
    """nav.yaml's map block with replan_s and downsample from the hardware where it says null, and the
    navigator's goal_tolerance (how near an "arrived" can be)."""
    cfg = dict(block, goal_tolerance=goal_tolerance)
    settings = nav_settings(caps)
    for k in ("replan_s", "downsample"):
        if cfg[k] is None:
            cfg[k] = settings[k]
    return cfg


class MapNavNode(Node):
    def __init__(self):
        super().__init__("map_nav")
        default = os.path.join(get_package_share_directory("r2_nav"), "config", "nav.yaml")
        path = config_path(self.declare_parameter("config", default).value)
        self.slam = self.declare_parameter("slam", "off").value
        self.map_name = self.declare_parameter("map", "").value
        self.since = self.declare_parameter("since", 0.0).value
        self.saved = 0                # maps saved since this node started: the console sees its own save end
        try:
            nav = load_nav(path)
        except (OSError, NavConfigError) as e:
            self.get_logger().error(f"nav.yaml: {e} (using the defaults)")
            nav = DEFAULTS
        self.caps = hardware_caps()
        cfg = map_cfg(nav["map"], self.caps, nav["goal_tolerance"])
        backend = nav_tier(self.caps, forced=cfg["tier"])
        self.nav2 = self._nav2_clients() if backend == "nav2" else None
        if self.nav2 is None:
            backend = "light"
        # tier in /map_nav/state is this backend: the navigator lets Nav2's velocities in only when it is nav2
        self.mn = MapNav(cfg, backend=backend, mapping=self.slam == "mapping")
        self.goal_seq = 0            # nav2: the goal out now (results of older ones are not ours)
        self.goal_handle = None
        self.unsent = None           # nav2: a goal waiting for its action server to come up (or to accept it)
        self.pending_goal = None     # nav2: (client, goal, kind) last sent, sent again if refused at start-up
        self.first_try, self.next_try = -math.inf, -math.inf
        self.send_future = None      # nav2: the accept of the goal last sent, while in flight
        self.send_error_logged = False   # one error line per goal, not one per retry
        self.match_range = match_range(self.caps)
        self.watch = LocalizationWatch()
        self.placed = self.slam != "localize"   # on a saved map, not until a person says where he is (locate node)
        self.start = MapStart(self.slam)   # where the map started, saved with it: localizing starts R2 there
        self.refusal = mode_refusal("patrol", self.caps, with_route=True)

        self.grid = None             # the full map (the match uses it; the plan a downsampled copy)
        self.map_error = ""
        self.map_odom = None         # (x, y, th) of map -> odom
        self.match = None
        self.route = []
        self.route_text = None
        self.mode, self.auto = None, False
        self.tier = backend          # this hardware's; Explore always plans here (Nav2 knows no low things)
        self.low = LowThings()       # Explore: what the lidar does not see, on the map
        self.trail = Trail()         # Explore: where he has been
        self.turn_room = nav["turn_room"]
        self.note = None             # (time, text) of the last command's result
        self.saving = None           # (deadline, name, future) while serialize_map works
        self.maps, self.maps_t = [], -math.inf
        self.last_path = None

        self.sensors_reloader = Reloader(lambda: sensors_path(
            os.path.join(get_package_share_directory("r2_sensors"), "config", "sensors.yaml")))
        self.lidar = None
        self._reload_sensors()

        try:
            from slam_toolbox.srv import SerializePoseGraph
            self.serialize_cli = self.create_client(SerializePoseGraph, SERIALIZE_SERVICE)
            self.serialize_req = SerializePoseGraph.Request
        except ImportError:
            self.serialize_cli = None                     # no slam_toolbox here: saving says slam is off

        if map_name_ok(self.map_name):
            self.route = load_route(self.map_name)        # the route saved with the map R2 localizes in
            if self.route:
                self.mn.on_route(self.route)

        latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        map_qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL, reliability=ReliabilityPolicy.RELIABLE)
        self.pub_goal = self.create_publisher(String, "/nav/path_goal", 10)
        self.pub_loc = self.create_publisher(Bool, "/map_nav/localized", latched)
        self.pub_state = self.create_publisher(String, "/map_nav/state", 10)
        self.pub_plan = self.create_publisher(Path, "/nav/plan", latched)
        self.pub_route = self.create_publisher(String, "/nav/route", latched)
        self.create_subscription(OccupancyGrid, "/map", self._on_map, map_qos)
        self.create_subscription(TFMessage, "/tf", self._on_tf, 100, raw=True)
        self.odom_in = Latest(Odometry, lambda data, _t: read_pose(data))
        self.create_subscription(Odometry, "/odom", lambda b: self.odom_in.put(self._now(), b), 10, raw=True)
        self.scan_raw = None
        self.create_subscription(LaserScan, "/scan", self._on_scan, qos_profile_sensor_data, raw=True)
        for topic in ("/nav/goal", "/explore/goal"):
            self.create_subscription(PoseStamped, topic, lambda m, t=topic: self._on_goal(m, t), 10)
        self.create_subscription(String, "/nav/low_points", self._on_low, 10)
        self.create_subscription(Empty, "/nav/cancel", lambda _m: self.mn.on_cancel(), 10)
        self.create_subscription(String, "/nav/route", self._on_route, latched)
        self.create_subscription(String, "/r2/mode", self._on_mode, latched)
        self.create_subscription(Bool, "/r2/auto_mode", self._on_auto, latched)
        self.create_subscription(String, "/nav/state", self._on_nav_state, 10)
        self.create_subscription(String, "/map_nav/cmd", self._on_cmd, 10)
        if self.slam == "localize":
            self.create_subscription(Bool, "/locate/placed", self._on_placed, map_qos)
        # just after a change of map a latched topic hands over the old map's route again (not after a crash of this node)
        now = self._now()
        self.old_routes_until = now + OLD_ROUTES_S if now - self.since < JUST_CHANGED_S else -math.inf
        self.create_timer(TICK_S, self._tick)
        self.create_timer(MATCH_S, self._match)
        self.create_timer(1.0, self._reload_sensors)
        self.get_logger().info(f"map_nav ready ({path}; slam {self.slam}, map {self.map_name or '-'})")

    def _now(self):
        return time.time()

    # ---------- Nav2's actions (nav2 tier) ----------
    def _nav2_clients(self):
        try:
            from nav2_msgs.action import FollowWaypoints, NavigateToPose
            from rclpy.action import ActionClient
        except ImportError as e:
            self.get_logger().error(f"nav2 tier, but nav2_msgs cannot be imported ({e}): light tier")
            return None
        return {"navigate_to_pose": (ActionClient(self, NavigateToPose, "navigate_to_pose"), NavigateToPose),
                "follow_waypoints": (ActionClient(self, FollowWaypoints, "follow_waypoints"), FollowWaypoints)}

    def _pose_stamped(self, x, y, yaw):
        p = PoseStamped()
        p.header.frame_id = "map"
        p.header.stamp = self.get_clock().now().to_msg()
        p.pose.position.x, p.pose.position.y = float(x), float(y)
        p.pose.orientation.z, p.pose.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
        return p

    def _nav2_request(self, req, pose):
        """map_nav_core's request: the goal out is cancelled first (a new one replaces it), then the
        new one is sent (when its server is up; until then it waits in unsent)."""
        self.goal_seq += 1
        self.unsent = None
        if self.goal_handle is not None:
            self.goal_handle.cancel_goal_async()
            self.goal_handle = None
        if req["action"] == "cancel":
            return
        here = pose[:2] if pose is not None else None
        if req["action"] == "navigate_to_pose":
            client, action = self.nav2["navigate_to_pose"]
            goal = action.Goal()
            x, y = req["pose"]
            goal.pose = self._pose_stamped(x, y, heading(here or (x, y), (x, y)))
        else:
            client, action = self.nav2["follow_waypoints"]
            goal = action.Goal()
            goal.number_of_loops = 0
            goal.goal_index = int(req["start"])          # 04 section 5.2: from the route point it is on
            pts = req["poses"]
            # each point faces the way from the one before (the first from the last: a loop), the
            # point it starts at the way from R2
            goal.poses = [self._pose_stamped(x, y, heading(here if i == req["start"] and here else pts[i - 1], (x, y)))
                          for i, (x, y) in enumerate(pts)]
        self.unsent = (self.goal_seq, client, goal, req["action"])
        self.first_try, self.next_try = self._now(), -math.inf
        self.send_error_logged = False
        self._send_unsent()

    def _send_unsent(self):
        seq, client, goal, kind = self.unsent
        if not client.server_is_ready():
            if self._now() - self.first_try >= NAV2_START_S:
                self.unsent = None                    # Nav2 never came up: said, and nothing drives
                self.get_logger().error(f"Nav2's {kind} server not up after {NAV2_START_S:.0f} s: Nav2 not available")
                self.mn.on_nav2_unavailable()
            return                                    # Nav2 still starting: sent at a later tick
        if self._now() < self.next_try:
            return
        self.unsent = None
        self.next_try = self._now() + RESEND_S
        stamp = self.get_clock().now().to_msg()        # a goal sent again carries a fresh stamp
        for p in ([goal.pose] if kind == "navigate_to_pose" else goal.poses):
            p.header.stamp = stamp
        self.pending_goal = (client, goal, kind)
        future = client.send_goal_async(
            goal, feedback_callback=lambda fb: self._on_feedback(seq, kind, fb))
        self.send_future = future
        future.add_done_callback(lambda f: self._on_goal_response(seq, f))

    def on_exit(self):
        """Shutting down (or respawning): Nav2's goal goes with this node."""
        if self.goal_handle is not None:
            self.goal_handle.cancel_goal_async()
            return
        fut = self.send_future
        if fut is not None and not fut.done():       # accepted or not is not known yet: wait a little
            try:
                import rclpy
                rclpy.spin_until_future_complete(self, fut, timeout_sec=0.5)
                handle = fut.result() if fut.done() else None
                if handle is not None and handle.accepted:
                    handle.cancel_goal_async()
            except Exception:                          # noqa: BLE001 - shutting down: best effort only
                pass

    def _on_feedback(self, seq, kind, fb):
        if seq == self.goal_seq and kind == "follow_waypoints":
            self.mn.on_action_feedback(fb.feedback.current_waypoint)

    def _on_goal_response(self, seq, future):
        try:
            handle = future.result()
        except Exception as e:                        # noqa: BLE001 - the action failed: said, not raised
            handle = None
            if not self.send_error_logged:            # it is tried again every second: said once
                self.send_error_logged = True
                self.get_logger().error(f"Nav2 goal not sent: {e}")
        if seq != self.goal_seq:                      # replaced or cancelled meanwhile
            if handle is not None and handle.accepted:
                handle.cancel_goal_async()
            return
        if handle is None or not handle.accepted:
            if self._now() - self.first_try < NAV2_START_S:
                # an inactive server refuses goals (its lifecycle is still activating, e.g. right after a
                # restart while the map -> odom transform comes up): the same goal again a little later
                self.unsent = (seq, self.pending_goal[0], self.pending_goal[1], self.pending_goal[2])
                return
            self.get_logger().warning(f"Nav2 refused the goal for {NAV2_START_S:.0f} s: given up")
            self.mn.on_action_result("ABORTED")       # refused: as if it gave up
            return
        self.goal_handle = handle
        handle.get_result_async().add_done_callback(lambda f: self._on_result(seq, f))

    def _on_result(self, seq, future):
        if seq != self.goal_seq:
            return
        self.goal_handle = None
        try:
            got = future.result()
        except Exception as e:                        # noqa: BLE001
            self.get_logger().error(f"Nav2 result not read: {e}")
            self.mn.on_action_result("ABORTED")
            return
        status = STATUS.get(got.status, "ABORTED")
        missed = missed_indices(got.result)
        self.get_logger().info(f"Nav2 action ended {status}" + (f", missed {list(missed)}" if missed else ""))
        self.mn.on_action_result(status, missed)

    # ---------- inputs ----------
    def _reload_sensors(self):
        sensors = self.sensors_reloader.poll()
        if sensors is not None:
            self.lidar = next((s for s in in_use(sensors).values() if is_lidar(s)), None)

    def _on_map(self, m):
        o = m.info.origin
        yaw = yaw_of_quat(o.orientation)
        if abs(yaw) > 1e-3:
            self.map_error = f"map not used: its origin is turned {math.degrees(yaw):.1f} deg (only 0 is supported)"
            self.get_logger().error(self.map_error)
            self.grid = None                            # not the old map either: no plan, no match
            self.mn.clear_map()
            return
        self.map_error = ""
        self.grid = GridMap.from_fields(m.info.width, m.info.height, m.info.resolution,
                                        o.position.x, o.position.y, m.data)
        self._plan_grid()

    def _plan_grid(self):
        """The map the plan uses. In Explore, with what the distance sensors found and with R2 himself
        in it (he may stand on floor the lidar has not seen)."""
        if self.grid is None:
            return
        grid = self.grid
        if self.mode == "explore":
            pose = self._pose_map(self._now())
            if pose is not None:
                self.trail.add(pose)
                grid = with_robot(grid, pose, self.trail.points)
            grid = self.low.overlay(self._now(), grid)
        self.mn.on_map(grid)

    def _on_low(self, m):
        if self.mode != "explore" or self.map_odom is None:
            return
        if self.low.add(self._now(), [compose(self.map_odom, (x, y, 0.0))[:2] for x, y in json.loads(m.data)]):
            self._plan_grid()

    def _odom_pose(self, now):
        got = self.odom_in.peek()
        if got is None or now - got[0] > ODOM_STALE:
            return None
        return got[1]

    def _on_tf(self, data):
        if b"map\x00" not in data:                    # most of /tf is odom -> base_link: not even read
            return
        for t in deserialize_message(data, TFMessage).transforms:
            if t.header.frame_id == "map" and t.child_frame_id == "odom":
                now = self._now()
                tr = t.transform
                self.map_odom = (tr.translation.x, tr.translation.y, yaw_of_quat(tr.rotation))
                self.watch.on_map_odom(now, *self.map_odom, odom_pose=self._odom_pose(now))

    def _on_scan(self, data):
        self.scan_raw = data

    def _on_goal(self, m, topic="/nav/goal"):
        if not goal_wanted(self.mode, topic):
            return
        if topic == "/explore/goal" and not m.header.frame_id:
            self.mn.on_cancel()                        # Explore withdraws its goal
        elif m.header.frame_id == "map":
            self.mn.on_goal(self._now(), m.pose.position.x, m.pose.position.y)
        else:
            self.mn.on_odom_goal()                     # the user's latest goal is not on the map: drop ours

    def _set_route(self, points):
        self.route = points
        self.mn.on_route(points)
        note = keep_route(self.slam, self.map_name, points)   # localizing: saved with the map at once
        if note is not None:
            self._note(note)

    def _on_route(self, m):
        if self._now() < self.old_routes_until:
            self._note("route not used: the map has just changed, send it again")
            return                                     # latched from before this map: points of the old one
        if m.data == self.route_text:                  # the latched copy of the same route
            return
        self.route_text = m.data
        points = parse_route(m.data)
        if points is None:
            self._note("route not used: it must be a list of up to 50 [x, y]")
            return
        self._set_route(points)

    def _on_mode(self, m):
        changed = leaves_explore(self.mode, m.data)
        self.mode = m.data
        if changed:                                    # both run as goto: the goal is dropped here
            self.mn.on_cancel()
            if self.goal_handle is not None or self.unsent is not None:
                self._nav2_request({"action": "cancel"}, None)
            self.mn.sent = None
            self.mn.backend = "light" if self.mode == "explore" else self.tier
            self.mn.wide = self.turn_room if self.mode == "explore" else 0.0
            self.low.clear()
            self.trail.clear()
            self._plan_grid()
        self.mn.on_mode(nav_mode(self.mode), self.auto)

    def _on_auto(self, m):
        self.auto = m.data
        self.mn.on_mode(nav_mode(self.mode), self.auto)

    def _on_placed(self, m):
        self.placed = m.data

    def _on_nav_state(self, m):
        try:
            s = json.loads(m.data)
        except ValueError:
            return
        if isinstance(s, dict) and isinstance(s.get("state"), str):
            self.mn.on_nav_state(s["state"], s.get("goal_source", "odom"))

    def _note(self, text):
        self.note = (self._now(), text)
        self.get_logger().info(text)

    def _on_cmd(self, m):
        try:
            cmd = json.loads(m.data)
        except ValueError:
            cmd = None
        op = cmd.get("op") if isinstance(cmd, dict) else None
        if op == "save":
            self._save(cmd.get("name"))
        elif op == "route":
            points = parse_route(json.dumps(cmd.get("points")))
            if points is None:
                self._note("route not used: it must be a list of up to 50 [x, y]")
            else:
                # on /nav/route like the console's, so the navigator lets the plan's goals in again;
                # _on_route (this node's own subscription) takes it from there
                self.pub_route.publish(String(data=json.dumps([[x, y] for x, y in points])))
        else:
            self._note('command not understood: {"op": "save", "name": ...} or {"op": "route", "points": [...]}')

    def _save(self, name):
        if not map_name_ok(name):
            self._note("map not saved: bad name (lower-case letters, digits, '_' and '-', up to 32)")
            return
        if self.saving is not None:
            self._note("map not saved: still saving the last one")
            return
        if self.serialize_cli is None or self.slam == "off" or not self.serialize_cli.service_is_ready():
            self._note("map not saved: slam is off")
            return
        req = self.serialize_req()
        req.filename = map_base(name)
        try:
            # slam_toolbox does not make the folder: on a droid with no map yet it failed with 255
            os.makedirs(os.path.dirname(req.filename), exist_ok=True)
        except OSError as e:
            self._note(f"map not saved: {e.strerror}")
            return
        self.saving = (self._now() + SAVE_TIMEOUT, name, self.serialize_cli.call_async(req))

    def _check_save(self, now):
        deadline, name, future = self.saving
        if future.done():
            self.saving = None
            try:
                result = future.result().result
            except Exception as e:                     # noqa: BLE001 - the service failed: said, not raised
                self._note(f"map not saved: {e}")
                return
            if result != SERIALIZE_OK:
                self._note(f"map not saved: the map program refused it (error {result})")
                return
            try:
                self.start.save(name)                 # first: a failed route write leaves no old start
                save_route(name, self.route)
                if self.slam == "mapping":
                    save_grid(name, self.grid)
            except OSError as e:
                self._note(f"map saved as {name}, not all of what goes with it: {e.strerror}")
                return
            self.maps_t = -math.inf
            self.saved += 1
            self._note(f"map saved as {name}")
        elif now > deadline:
            self.saving = None
            future.cancel()
            self._note(f"map not saved: the map did not answer in {SAVE_TIMEOUT:.0f} s")

    # ---------- the timers ----------
    def _pose_map(self, now):
        odom = self._odom_pose(now)
        if odom is None or self.map_odom is None:
            return None
        pose = compose(self.map_odom, odom)
        return pose if all(math.isfinite(v) for v in pose) else None

    def _match(self):
        now = self._now()
        pose = self._pose_map(now)
        if self.grid is None or pose is None or self.scan_raw is None:
            return
        s = deserialize_message(self.scan_raw, LaserScan)
        self.scan_raw = None
        pts = scan_points(s.ranges, s.angle_min, s.angle_increment, s.range_min, s.range_max, *lidar_pose(self.lidar))
        self.match = match_ratio(self.grid, pose, pts, max_range=self.match_range)
        self.watch.on_match(now, self.match)

    def _tick(self):
        now = self._now()
        if self.saving is not None:
            self._check_save(now)
        pose = self._pose_map(now)
        self.start.see(pose)
        loc, loc_why = self.watch.state(now), self.watch.why
        if not self.placed:              # the scan matching the map is not enough: two rooms can look the same
            loc, loc_why = "unknown", "say where R2 is: Setup, Motion, Map and route"
        out = self.mn.step(now, pose, loc, loc_why="" if loc == "ok" else loc_why)
        if out.request is not None:
            self._nav2_request(out.request, pose)
        elif self.unsent is not None:
            self._send_unsent()
        if out.target is not None and self.map_odom is not None:
            x, y = to_child(self.map_odom, *out.target)
            self.pub_goal.publish(String(data=json.dumps(
                {"x": round(x, 3), "y": round(y, 3), "remaining": round(out.remaining, 3), "final": out.final})))
        self.pub_loc.publish(Bool(data=loc == "ok"))
        if out.path != self.last_path:
            self.last_path = out.path
            self._publish_plan(out.path)
        if now - self.maps_t >= MAPS_EVERY:
            self.maps, self.maps_t = list_maps(), now
        why = self.map_error or out.why
        if self.unsent is not None:
            why += " (waiting for Nav2 to start)"
        if self.note is not None and now - self.note[0] <= NOTE_S:
            why = self.note[1]
        r = lambda v: None if v is None else round(v, 3)   # noqa: E731
        self.pub_state.publish(String(data=json.dumps({
            "state": out.state, "why": why, "goal_why": out.why, "loc": loc, "placed": self.placed, "match": r(self.match),
            "pose_map": None if pose is None else [r(v) for v in pose],
            "slam_on": self.watch.tf_fresh(self._now()),
            "map_odom": None if self.map_odom is None else [round(v, 4) for v in self.map_odom],
            "remaining": r(out.remaining), "path": [[r(x), r(y)] for x, y in out.path],
            "route": [[x, y] for x, y in self.route], "route_i": out.route_i,
            "maps": self.maps, "saved": self.saved, "map": self.map_name, "slam": self.slam, "tier": self.mn.backend,
            "refusal": self.refusal,
            "held": bool(out.state == "idle" and self.mn.mode == "patrol" and self.mn.held),  # Patrol waits: no wander
            "stamp": r(time.time()),   # Pi clock: the console shows only current data
        })))

    def _publish_plan(self, points):
        msg = Path()
        msg.header.frame_id = "map"
        msg.header.stamp = self.get_clock().now().to_msg()
        for x, y in points:
            p = PoseStamped()
            p.header.frame_id = "map"
            p.pose.position.x, p.pose.position.y = float(x), float(y)
            p.pose.orientation.w = 1.0
            msg.poses.append(p)
        self.pub_plan.publish(msg)


def main():
    run(MapNavNode)


if __name__ == "__main__":
    main()
