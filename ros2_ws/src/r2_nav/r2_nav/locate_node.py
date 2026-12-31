# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""locate: where R2 is on the saved map (slam:=localize). It looks by itself once the map is chosen, says how
sure it is, and tells slam_toolbox only when a person says yes. It never moves R2. The search is locate_core and
the steps locate_task (both pure); this node subscribes, converts and runs the search in a thread.

  in   /map           nav_msgs/OccupancyGrid    only without <map>.grid.npz (maps saved before 2026-12-31)
  in   /scan, /odom   raw; not even subscribed to once R2 is placed
  in   /tf            only map -> odom, to see that slam_toolbox took the place
  in   /locate/cmd    std_msgs/String  JSON {"op": "find" | "turn" | "place" | "yes" | "no"}; place: "pose" [x, y, th]
                      in map; yes: "id" of the offer it answers
  out  /locate/state  std_msgs/String  JSON for the console, 5 times a second (locate_task.report)
  out  /locate/placed std_msgs/Bool    latched: map_nav does not call R2 localized without it
  out  /initialpose   geometry_msgs/PoseWithCovarianceStamped   slam_toolbox puts R2 there, with no restart

    ros2 run r2_nav locate --ros-args -p map:=<name>
"""
import json
import math
import os
import threading
import time
from collections import deque

from ament_index_python.packages import get_package_share_directory
from geometry_msgs.msg import PoseWithCovarianceStamped
from nav_msgs.msg import OccupancyGrid, Odometry
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
from rclpy.serialization import deserialize_message
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool, String
from tf2_msgs.msg import TFMessage

from r2_nav.grid_map import GridMap
from r2_nav.locate_core import Locator
from r2_nav.locate_task import NEAR_M, NEAR_RAD, LocateTask
from r2_nav.map_nav_node import yaw_of_quat
from r2_nav.nav_core import is_lidar
from r2_nav.navigator_node import read_pose
from r2_nav.route_core import load_grid
from r2_nav.shaping import lidar_pose, scan_points
from r2_nav.spin import run
from r2_sensors.config import Reloader, in_use
from r2_sensors.config import config_path as sensors_path

TICK_S = 0.1
STATE_S = 0.2            # the console takes what is over 0.5 s old for old


class LocateNode(Node):
    def __init__(self):
        super().__init__("locate")
        self.map_name = self.declare_parameter("map", "").value
        self.task = LocateTask()
        self.locator = self.building = None
        self.map_odom = None
        self.poses = deque(maxlen=100)      # (time, pose): where R2 was when a scan was taken
        self.subs = []
        self.state_t, self.said, self.placed_said = -math.inf, None, None
        self.done = deque()                 # what the threads leave for the tick
        self.reloader = Reloader(lambda: sensors_path(
            os.path.join(get_package_share_directory("r2_sensors"), "config", "sensors.yaml")))
        self.lidar = None
        self._reload_sensors()

        latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL, reliability=ReliabilityPolicy.RELIABLE)
        self.pub_state = self.create_publisher(String, "/locate/state", 10)
        self.pub_placed = self.create_publisher(Bool, "/locate/placed", latched)
        self.pub_pose = self.create_publisher(PoseWithCovarianceStamped, "/initialpose", 10)
        self.create_subscription(String, "/locate/cmd", self._on_cmd, 10)
        grid = load_grid(self.map_name)
        self.map_sub = None
        if grid is not None:
            self._build(grid)
        else:
            self.get_logger().info("no saved grid with this map: using /map")
            self.map_sub = self.create_subscription(OccupancyGrid, "/map", self._on_map, latched)
        self.create_timer(TICK_S, self._tick)
        self.create_timer(1.0, self._reload_sensors)
        self.get_logger().info(f"locate ready (map {self.map_name or '-'})")

    def _reload_sensors(self):
        sensors = self.reloader.poll()
        if sensors is not None:
            self.lidar = next((s for s in in_use(sensors).values() if is_lidar(s)), None)

    # ---------- the map ----------
    def _on_map(self, m):
        if self.building is not None:
            return                           # the first one only: later ones carry R2's own scans, maybe misplaced
        if abs(yaw_of_quat(m.info.origin.orientation)) > 1e-3:
            self.get_logger().error("map not used: its origin is turned")
            return
        self._build(GridMap.from_fields(m.info.width, m.info.height, m.info.resolution,
                                        m.info.origin.position.x, m.info.origin.position.y, m.data))

    def _build(self, grid):
        def work():
            self.locator = Locator(grid.cells, grid.resolution, grid.origin_x, grid.origin_y)
        self.building = threading.Thread(target=work, daemon=True)
        self.building.start()

    # ---------- what comes in ----------
    def _listen(self, on):
        """Placed: nothing to listen to, and nothing spent."""
        if on and not self.subs:
            self.poses.clear()
            self.map_odom = None
            self.subs = [
                self.create_subscription(Odometry, "/odom", self._on_odom, 10, raw=True),
                self.create_subscription(LaserScan, "/scan", self._on_scan, qos_profile_sensor_data, raw=True),
                self.create_subscription(TFMessage, "/tf", self._on_tf, 100, raw=True)]
        elif not on and self.subs:
            for s in self.subs:
                self.destroy_subscription(s)
            self.subs = []

    def _on_odom(self, data):
        now, pose = time.time(), read_pose(data)
        self.poses.append((now, pose))
        self.task.on_odom(now, pose)

    def _on_scan(self, data):
        now = time.time()
        s = deserialize_message(data, LaserScan)
        x, y, yaw = lidar_pose(self.lidar)
        pts = scan_points(s.ranges, s.angle_min, s.angle_increment, s.range_min, s.range_max, x, y, yaw)
        at = s.header.stamp.sec + s.header.stamp.nanosec * 1e-9 + max(0.0, s.scan_time) / 2      # the middle of the sweep
        if not 0 <= now - at < 1.0:
            at = now
        pose = min(self.poses, key=lambda p: abs(p[0] - at))[1] if self.poses else None
        self.task.on_scan(now, pts, pose, (x, y))

    def _on_tf(self, data):
        if b"map\x00" not in data:
            return
        for t in deserialize_message(data, TFMessage).transforms:
            if t.header.frame_id == "map" and t.child_frame_id == "odom":
                tr = t.transform
                self.map_odom = (tr.translation.x, tr.translation.y, yaw_of_quat(tr.rotation))

    def _on_cmd(self, m):
        try:
            cmd = json.loads(m.data)
        except ValueError:
            cmd = None
        if self.task.on_command(time.time(), cmd):
            self.get_logger().info(f"order: {m.data}")
            self._publish(time.time())
        else:
            self.get_logger().warning(f"order not used: {m.data[:120]}")

    # ---------- the search ----------
    def _search(self, job, kind, points, lidar, extra):
        t = time.monotonic()
        try:
            if kind == "place":
                x, y, th = extra
                place = self.locator.fit(points, lidar, (x, y, th, NEAR_M, NEAR_RAD))
                self.done.append(lambda: self.task.on_fit(job, place, extra))
                said = "nothing near" if place is None else f"match {place.match:.2f}"
            else:
                r = self.locator.search(points, lidar, turned=extra)
                self.done.append(lambda: self.task.on_result(job, r))
                said = f"{r.percent} % (match {r.match:.2f}, lead {r.lead:.2f}, grip {r.grip:.2f}, {r.points} points) {r.why}"
        except Exception as e:               # noqa: BLE001 - said on the console, not lost in a thread
            text = f"{type(e).__name__}: {e}"
            self.done.append(lambda: self.task.on_error(job, text))
            said = text
        self.get_logger().info(f"{kind}: {said}, {time.monotonic() - t:.1f} s")

    def _tick(self):
        now = time.time()
        while self.done:
            self.done.popleft()()
        self._listen(self.task.state != "placed")
        act = self.task.step(now, self.locator is not None, self.map_odom)
        if act is not None and act[0] == "search":
            threading.Thread(target=self._search, args=act[1:], daemon=True).start()
        elif act is not None:
            self._send(act[1])
        if self.task.placed != self.placed_said:
            self.placed_said = self.task.placed
            self.pub_placed.publish(Bool(data=self.task.placed))
        if now - self.state_t >= STATE_S or self.task.state != self.said:
            self._publish(now)

    def _send(self, pose):
        x, y, th = pose
        self.map_odom = None                 # only what slam_toolbox says from here on counts
        msg = PoseWithCovarianceStamped()
        msg.header.frame_id = "map"
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.pose.pose.position.x, msg.pose.pose.position.y = x, y
        msg.pose.pose.orientation.z, msg.pose.pose.orientation.w = math.sin(th / 2), math.cos(th / 2)
        self.pub_pose.publish(msg)
        self.get_logger().info(f"/initialpose: x {x:.2f}, y {y:.2f}, {math.degrees(th):.0f} deg")

    def _publish(self, now):
        self.state_t, self.said = now, self.task.state
        self.pub_state.publish(String(data=json.dumps({**self.task.report(), "map": self.map_name, "stamp": round(now, 3)})))


def main():
    run(LocateNode)


if __name__ == "__main__":
    main()
