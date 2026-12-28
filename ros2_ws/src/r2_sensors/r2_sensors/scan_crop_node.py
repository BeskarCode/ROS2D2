# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""/scan_raw -> /scan without the rays the droid's own body hides: the lidar sits on the
front foot and only sees ahead. The angle comes from the lidar's fov_deg in sensors.yaml
(our own node instead of laser_filters: the blind sectors come from sensors.yaml and Adjust needs its scans).

    ros2 run r2_sensors scan_crop

It also keeps the last MIN_SCANS raw scans for the console's Adjust button (Setup -> Sensors):
/lidar/auto_align (std_srvs/Trigger) answers with a JSON proposal of yaw_deg, fov_deg and
blind_sectors (r2_sensors.auto_align), worked out from where the lidar sees R2's own body. It writes
nothing and never waits: only scans of the last 2 s with the lidar's current settings count.
"""

import array
import math
import time
from collections import deque

from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan
from std_srvs.srv import Trigger

from r2_sensors.auto_align import MIN_SCANS, answer, fresh_scans

from r2_sensors.config import Reloader, angle_bounds, config_path, lidar_name, scan_sectors
from r2_sensors.scan import blanked
from r2_sensors.sensor_tf_node import default_config


class ScanCrop(Node):
    def __init__(self):
        super().__init__("scan_crop")
        default = self.declare_parameter("config", default_config()).value
        self.reloader = Reloader(lambda: config_path(default))
        self.reloader.poll()
        self.create_timer(1.0, self.reloader.poll)
        self.warned = False
        self._cache = (None, ())        # (scan geometry + settings, the indices to blank)
        self.pub = self.create_publisher(LaserScan, "scan", 10)
        self.recent = deque(maxlen=MIN_SCANS)      # (time, raw scan) for /lidar/auto_align
        self.lidar_key = None                       # its settings: a change (upside down...) starts afresh
        self.create_service(Trigger, "lidar/auto_align", self.on_auto_align)
        self.create_subscription(LaserScan, "scan_raw", self.on_scan, qos_profile_sensor_data)

    def on_scan(self, msg):
        # a copy of the raw ranges first: cropping below blanks them in place
        name = lidar_name(self.reloader.sensors)
        key = None if name is None else repr(sorted(self.reloader.sensors[name].items()))
        if key != self.lidar_key:
            self.lidar_key = key
            self.recent.clear()
        self.recent.append((time.monotonic(), msg.angle_min, msg.angle_increment, list(msg.ranges)))
        name = lidar_name(self.reloader.sensors)
        if name is None:
            if not self.warned:
                self.get_logger().warning("no lidar in sensors.yaml: /scan is not cut")
                self.warned = True
        else:
            lower, upper = angle_bounds(self.reloader.sensors[name])
            sectors = scan_sectors(self.reloader.sensors[name])
            key = (len(msg.ranges), msg.angle_min, msg.angle_increment, lower, upper, tuple(sectors))
            if self._cache[0] != key:
                self._cache = (key, blanked(*key[:5], sectors))
            ranges = msg.ranges
            if not isinstance(ranges, array.array):      # in place when it can (rclpy gives array('f'))
                ranges = array.array("f", ranges)
            for i in self._cache[1]:
                ranges[i] = math.inf
            msg.ranges = ranges
        self.pub.publish(msg)


    def on_auto_align(self, request, response):
        name = lidar_name(self.reloader.sensors)
        response.success, response.message = answer(
            fresh_scans(self.recent, time.monotonic()), None if name is None else self.reloader.sensors[name])
        return response


def main():
    from r2_sensors.spin import run
    run(ScanCrop)


if __name__ == "__main__":
    main()
