# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The explore node: the head of Explore (logic in explore_core). It looks at the map slam_toolbox is
building and gives the next goal; map_nav plans it and the navigator drives it with all its safety. It
never gives a velocity. In a process of its own: looking over the map (up to 90 ms on a Pi 4) never
holds up the navigator's tick. Only while Explore is on with the autonomous mode on; otherwise silent.

  in   /r2/mode, /r2/auto_mode               which mode is on (latched, from the Mega bridge)
  in   /map               nav_msgs/OccupancyGrid     slam_toolbox's map (kept raw until it is needed)
  in   /map_nav/state     std_msgs/String    where R2 is on the map, how its goal is going
  in   /nav/state         std_msgs/String    the navigator: "arrived" / "gave up" (goals in odom)
  in   /nav/low_points    std_msgs/String    what only the distance sensors saw (odom)
  in   /nav/cancel        std_msgs/Empty     stop exploring until the mode is switched on again
  out  /explore/goal      geometry_msgs/PoseStamped  the next goal: map, or odom until R2 is localized; with no
                                                     frame, the last one is withdrawn (one topic: in order)
  out  /map_nav/cmd       std_msgs/String    at the end: save the map as "explore"
  out  /explore/state     std_msgs/String    JSON for the console, 2 Hz while it is on

Parameters: explore.<key> of nav.yaml (changeable live), config (nav.yaml), slam (as launched).

    ros2 run r2_nav explore
"""
import json
import math
import os
import time

from ament_index_python.packages import get_package_share_directory
from geometry_msgs.msg import PoseStamped
from nav_msgs.msg import OccupancyGrid
from rcl_interfaces.msg import SetParametersResult
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from rclpy.serialization import deserialize_message
from std_msgs.msg import Bool, Empty, String

from r2_nav.explore_core import Explorer, GoalWatch, LowThings, Trail, with_robot
from r2_nav.grid_map import GridMap
from r2_nav.map_nav_node import compose, to_child
from r2_nav.nav_core import DEFAULTS, NavConfigError, config_path, declare_explore, explore_param_error, load_nav
from r2_nav.spin import run

TICK_S = 0.5
STATE_STALE = 2.0     # s: an older /map_nav/state is no pose
MAP_NAME = "explore"


class ExploreNode(Node):
    def __init__(self):
        super().__init__("explore")
        default = os.path.join(get_package_share_directory("r2_nav"), "config", "nav.yaml")
        path = config_path(self.declare_parameter("config", default).value)
        self.slam = self.declare_parameter("slam", "off").value
        try:
            nav = load_nav(path)
        except (OSError, NavConfigError) as e:
            self.get_logger().error(f"nav.yaml: {e} (using the defaults)")
            nav = DEFAULTS
        self.cfg = dict(nav["explore"], plan_radius=nav["map"]["plan_radius"])
        declare_explore(self, nav["explore"])
        self.add_on_set_parameters_callback(self._on_params)
        self.explorer, self.watch, self.low = Explorer(self.cfg), GoalWatch(), LowThings()
        self.trail = Trail()
        self.mode, self.auto, self.on = "", False, False
        self.map_raw, self.maps, self.grid, self.grid_n = None, 0, None, -1
        self.plan, self.plan_t = {}, -math.inf

        latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL, reliability=ReliabilityPolicy.RELIABLE)
        self.pub_goal = self.create_publisher(PoseStamped, "/explore/goal", 10)
        self.pub_cmd = self.create_publisher(String, "/map_nav/cmd", 10)
        self.pub_state = self.create_publisher(String, "/explore/state", 10)
        self.create_subscription(String, "/r2/mode", lambda m: setattr(self, "mode", m.data), latched)
        self.create_subscription(Bool, "/r2/auto_mode", lambda m: setattr(self, "auto", m.data), latched)
        self.create_subscription(OccupancyGrid, "/map", self._on_map, latched, raw=True)
        self.create_subscription(String, "/map_nav/state", self._on_plan, 10)
        self.create_subscription(String, "/nav/state", self._on_nav, 10)
        self.create_subscription(String, "/nav/low_points", self._on_low, 10)
        self.create_subscription(Empty, "/nav/cancel", self._on_cancel, 10)
        self.create_timer(TICK_S, self._tick)
        self.get_logger().info(f"explore ready ({path}; slam {self.slam})")

    def _on_params(self, params):
        for p in params:
            if p.name.startswith("explore."):
                key = p.name.split(".", 1)[1]
                err = explore_param_error(key, p.value)
                if err:
                    return SetParametersResult(successful=False, reason=err)
                self.cfg[key] = p.value            # the run reads this same dict
        return SetParametersResult(successful=True)

    # ---------- inputs ----------
    def _on_map(self, data):
        self.map_raw, self.maps = data, self.maps + 1

    def _on_plan(self, m):
        if self.on:
            self.plan, self.plan_t = json.loads(m.data), time.time()

    def _on_nav(self, m):
        if self.on:
            self.watch.on_nav(time.time(), json.loads(m.data).get("state"))

    def _on_low(self, m):
        map_odom = self.plan.get("map_odom")
        if self.on and map_odom is not None:
            self.low.add(time.time(), [compose(map_odom, (x, y, 0.0))[:2] for x, y in json.loads(m.data)])

    def _on_cancel(self, _m):
        if self.on:
            self.explorer.cancel("cancelled: switch the mode off and on to explore again")
            self._withdraw()          # a goal given while the cancel was on its way

    def _map(self):
        if self.map_raw is not None and self.grid_n != self.maps:
            m = deserialize_message(self.map_raw, OccupancyGrid)
            self.grid = GridMap.from_fields(m.info.width, m.info.height, m.info.resolution,
                                            m.info.origin.position.x, m.info.origin.position.y, m.data)
            self.grid_n = self.maps
        return self.grid

    # ---------- the tick ----------
    def _tick(self):
        now = time.time()
        on = self.mode == "explore" and self.auto
        if on and not self.on:
            self.explorer.start(now)
            self._withdraw()          # one of a run before (this node may have died)
            self.low.clear()
            self.trail.clear()
            self.plan, self.plan_t = {}, -math.inf
            self.get_logger().info("exploring")
        self.on = on
        if not on:
            return
        fresh = now - self.plan_t <= STATE_STALE
        pose = self.plan.get("pose_map") if fresh else None
        grid = self._map()
        if pose is not None:
            self.trail.add(pose)
        look = None if grid is None or pose is None else \
            lambda: self.low.overlay(now, with_robot(grid, pose, self.trail.points))     # only when it looks
        nav = self.watch.look(now, self.plan.get("state") if fresh else None, self.plan.get("goal_why", ""))
        before = self.explorer.state
        out = self.explorer.step(now, pose, self.plan.get("loc") == "ok", look if look else grid, self.maps, nav, self.slam,
                                 self.plan.get("slam_on", False))
        if out.withdraw:
            self._withdraw()
        if out.goal is not None:
            self._send(now, out)
        if out.save:
            self.pub_cmd.publish(String(data=json.dumps({"op": "save", "name": MAP_NAME})))
        if out.state != before:
            self.get_logger().info(f"{out.state}: {out.why}")
        x = self.explorer
        self.pub_state.publish(String(data=json.dumps({
            "state": out.state, "why": out.why, "goals": x.goals, "dropped": x.dropped,
            "seconds": round(x.seconds(now)), "start": None if x.start_at is None else [round(v, 2) for v in x.start_at],
            "stamp": round(now, 3)})))

    def _withdraw(self):
        self.pub_goal.publish(PoseStamped())      # no frame: no goal

    def _send(self, now, out):
        x, y = out.goal
        if out.frame == "odom":
            x, y = to_child(self.plan["map_odom"], x, y)
        m = PoseStamped()
        m.header.frame_id = out.frame
        m.header.stamp = self.get_clock().now().to_msg()
        m.pose.position.x, m.pose.position.y, m.pose.orientation.w = float(x), float(y), 1.0
        self.watch.sent(now, out.frame)
        self.pub_goal.publish(m)
        self.get_logger().info(f"{out.why}: ({x:.2f}, {y:.2f}) in {out.frame}")


def main():
    run(ExploreNode)


if __name__ == "__main__":
    main()
