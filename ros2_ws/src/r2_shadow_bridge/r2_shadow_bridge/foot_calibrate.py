# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Drive the feet forward at a fixed number of Sabertooth units to measure how fast that is.

The feet have no encoders, so the Mega bridge needs drive_units_per_mps from the real droid.
With the droid on the floor, the lidar running and 1.5 m clear ahead:

    ros2 run r2_shadow_bridge foot_calibrate --drive 30 --seconds 1.5   # measure metres

R2 weighs about 40 kg with two 150 W motors, so this is guarded (calib_guard): forward only, at
most 40 units and 2 s, it does not start with anything within 1.5 m of R2's centre in its way, and
it stops at once when something comes within 1 m, the lidar goes quiet or the autonomous mode goes
off. It waits for the autonomous mode to be switched on (off, then on: PS + L2 on the foot
controller); the stick stops it at any moment, as always. It sends units on
/foot/calibrate_units, which the bridge puts ahead of /foot/cmd_vel while they keep coming.
"""

import argparse
import sys
import time

import rclpy
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
from nav_msgs.msg import Odometry
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool, Int16MultiArray

from r2_nav.nav_core import HALF_WIDTH, clearance
from r2_nav.shaping import lidar_pose, scan_points
from r2_sensors.config import Reloader, config_path
from r2_sensors.sensor_tf_node import default_config

from r2_shadow_bridge.calib_guard import check_request, keep_going, may_start, sees_ahead, travelled
from r2_shadow_bridge.protocol import calibration_factor, switched_on

BRIDGE = "/mega_bridge"


def wait_for_switch_on(node, timeout=120.0):
    seen = []
    latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL,
                         reliability=ReliabilityPolicy.RELIABLE)
    node.create_subscription(Bool, "/r2/auto_mode", lambda m: seen.append(m.data), latched)
    print("Waiting for the autonomous mode to come on: press PS + L2 on the foot controller "
          "(twice if it is on already)...")
    end = time.monotonic() + timeout
    while not switched_on(seen) and time.monotonic() < end:
        rclpy.spin_once(node, timeout_sec=0.2)
    return switched_on(seen), seen


class Ahead:
    """The free corridor ahead of R2 from the lidar (/scan, already without R2's own body)."""

    def __init__(self, node):
        reloader = Reloader(lambda: config_path(default_config()))
        reloader.poll()
        lidar = next((s for s in reloader.sensors.values() if s.get("type") == "rplidar_c1"), None)
        if lidar is None:
            sys.exit("no lidar in sensors.yaml: the calibration needs it to stop before obstacles")
        why = sees_ahead(lidar)
        if why:
            sys.exit(f"not starting: {why} (only drive where it looks)")
        self.pose = lidar_pose(lidar)
        self.clear_m, self.at = 0.0, None
        self.odom = None              # (x, y) from /odom_rf2o, the lidar's own odometry
        node.create_subscription(LaserScan, "/scan", self._on_scan, qos_profile_sensor_data)
        node.create_subscription(Odometry, "/odom_rf2o", self._on_odom, 10)

    def _on_odom(self, m):
        self.odom = (m.pose.pose.position.x, m.pose.pose.position.y)

    def _on_scan(self, m):
        pts = scan_points(m.ranges, m.angle_min, m.angle_increment, m.range_min, m.range_max, *self.pose)
        self.clear_m = clearance(pts, 0.0, HALF_WIDTH + 0.05)
        self.at = time.monotonic()

    def age(self):
        return None if self.at is None else time.monotonic() - self.at


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    what = ap.add_mutually_exclusive_group(required=True)
    what.add_argument("--drive", type=int, help="Sabertooth drive units (forward > 0)")
    what.add_argument("--turn", type=int, help="Sabertooth turn units (refused: not guarded)")
    ap.add_argument("--seconds", type=float, default=1.5)
    ap.add_argument("--measured", type=float, help="metres measured; asked for if not given")
    args = ap.parse_args(rclpy.utilities.remove_ros_args()[1:])
    why = check_request(args.drive, args.turn, args.seconds)
    if why:
        sys.exit(why)
    units, turning = args.drive, False

    rclpy.init()
    node = rclpy.create_node("foot_calibrate")
    ahead = Ahead(node)
    pub = node.create_publisher(Int16MultiArray, "/foot/calibrate_units", 10)
    on, seen = wait_for_switch_on(node)
    if not on:
        sys.exit("the autonomous mode was not switched on" + ("" if seen else
                 f" (nothing heard on /r2/auto_mode: is {BRIDGE} running, same RMW and ROS_DOMAIN_ID?)"))
    time.sleep(1.0)               # the mode's sound, and the hand away from the stick
    rclpy.spin_once(node, timeout_sec=0.2)
    why = may_start(ahead.clear_m, ahead.age())
    if why:
        sys.exit(f"not starting: {why}")

    print(f"Driving at {units} units for {args.seconds} s (free ahead: {ahead.clear_m:.2f} m from the centre)")
    start = ahead.odom
    msg = Int16MultiArray(data=[units, 0])
    end = time.monotonic() + args.seconds
    why = None
    while time.monotonic() < end:
        rclpy.spin_once(node, timeout_sec=1 / 30)
        why = keep_going(ahead.clear_m, ahead.age(), seen[-1])
        if why:
            break
        pub.publish(msg)
    for _ in range(3):            # stop at once, without waiting for the bridge's timeout
        pub.publish(Int16MultiArray(data=[0, 0]))
        rclpy.spin_once(node, timeout_sec=0.05)
    if why:
        print(f"{why}: the run was cut short, do not use this measure")
        node.destroy_node()
        rclpy.try_shutdown()
        return

    end = time.monotonic() + 1.0      # let R2 come to a stop and rf2o catch up
    while time.monotonic() < end:
        rclpy.spin_once(node, timeout_sec=0.1)
    by_lidar = travelled(start, ahead.odom)
    if by_lidar is not None:
        print(f"the lidar (rf2o) saw R2 move {by_lidar:.2f} m")
    measured = args.measured
    if measured is not None and by_lidar is not None:
        print(f"you measured {measured:.2f} m: the factor below uses yours")
    if measured is None:
        measured = by_lidar if by_lidar is not None else float(input("Metres covered: "))
    name = "turn_units_per_radps" if turning else "drive_units_per_mps"
    value = calibration_factor(units, measured, args.seconds, turning)
    print(f"{name} = {value:.1f}")
    print(f"  try it:   ros2 param set {BRIDGE} {name} {value:.1f}")
    print(f"  keep it:  add '{name}: {value:.1f}' to the bridge's parameters")
    node.destroy_node()
    rclpy.try_shutdown()


if __name__ == "__main__":
    main()
