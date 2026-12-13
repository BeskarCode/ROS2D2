# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Start one camera node per entry in config/cameras.yaml.

    ros2 launch r2_camera cameras.launch.py
    ros2 launch r2_camera cameras.launch.py config:=/path/to/my_cameras.yaml
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

from r2_camera.config import apply_profile, config_path, fps_warnings, load_cameras, node_params
from r2_sensors.hardware import capabilities, detect_profile


def camera_nodes(context):
    path = config_path(LaunchConfiguration("config").perform(context))
    cameras = load_cameras(path)
    caps = capabilities(detect_profile())
    # an fps written in the file wins over the profile: say so when it asks for more than this Pi runs
    for line in fps_warnings(cameras, caps, path):
        print(f"[cameras.launch] WARNING {line}")
    if not cameras:
        print("[cameras.launch] no camera found (cameras.yaml is on auto and nothing is plugged in)")
    nodes = []
    for name, params in cameras.items():
        params = node_params(apply_profile(params, caps))
        nodes.append(Node(
            package="r2_camera",
            executable="camera_node",
            name="camera",
            namespace=f"cameras/{name}",
            parameters=[params],
            output="screen",
        ))
    return nodes


def generate_launch_description():
    default = os.path.join(get_package_share_directory("r2_camera"), "config", "cameras.yaml")
    return LaunchDescription([
        DeclareLaunchArgument("config", default_value=default,
                              description="YAML file with one block per camera"),
        OpaqueFunction(function=camera_nodes),
    ])
