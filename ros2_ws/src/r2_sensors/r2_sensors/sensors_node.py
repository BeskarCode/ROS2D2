# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""sensor_tf, scan_crop and lidar_motor in one process (NAV-15): each is light work (a mtime check a
second, a scan crop, a 1 Hz timer) and a Python process of its own cost ~35 MB of the Pi's RAM.
The nodes keep their own names, parameters and topics, as when they run alone.

    ros2 run r2_sensors sensors sensor_tf scan_crop lidar_motor

The separate executables (sensor_tf, scan_crop, lidar_motor) are still there: the simulator
starts scan_crop alone.
"""
import sys

from rclpy.utilities import remove_ros_args

NODE_NAMES = ("sensor_tf", "scan_crop", "lidar_motor")


def pick(argv):
    """The node names asked for on the command line (ROS arguments already removed), in the
    usual order; an unknown name or none at all is an error."""
    names = list(argv)
    bad = [n for n in names if n not in NODE_NAMES]
    if bad or not names:
        raise SystemExit(f"usage: sensors {' '.join(NODE_NAMES)} (one or more); unknown: {' '.join(bad)}")
    return [n for n in NODE_NAMES if n in names]


def node_class(name):
    if name == "sensor_tf":
        from r2_sensors.sensor_tf_node import SensorTf
        return SensorTf
    if name == "scan_crop":
        from r2_sensors.scan_crop_node import ScanCrop
        return ScanCrop
    from r2_sensors.lidar_motor_node import LidarMotor
    return LidarMotor


def main(args=None):
    from r2_sensors.spin import run
    argv = remove_ros_args(args if args is not None else sys.argv)[1:]
    run(*[node_class(n) for n in pick(argv)], args=args)


if __name__ == "__main__":
    main()
