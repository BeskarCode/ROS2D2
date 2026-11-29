# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""EXPERIMENT (branch nav2-explora), step 1 of trying Nav2: only draw a map. slam_toolbox takes the
lidar's /scan and our /odom (dead reckoning on the droid, the simulator's in the sim) and draws /map
while R2 is driven with the controller. Nothing drives from the map: the question is whether our
odometry, without wheel encoders, is good enough for a straight, closed map of the house.

    ros2 launch r2_nav mapping.launch.py               # with the droid (or the simulator) running
    ros2 service call /slam_toolbox/save_map slam_toolbox/srv/SaveMap "{name: {data: '/home/fernando/maps/casa'}}"

Needs slam_toolbox (sudo apt install ros-$ROS_DISTRO-slam-toolbox ros-$ROS_DISTRO-nav2-map-server).
"""

import os

from ament_index_python.packages import PackageNotFoundError, get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, LogInfo
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration


def generate_launch_description():
    params = os.path.join(get_package_share_directory("r2_nav"), "config", "slam.yaml")
    try:
        slam = get_package_share_directory("slam_toolbox")
    except PackageNotFoundError:
        return LaunchDescription([LogInfo(msg="[mapping.launch] slam_toolbox is not installed: "
                                              "sudo apt install ros-$ROS_DISTRO-slam-toolbox ros-$ROS_DISTRO-nav2-map-server")])
    return LaunchDescription([
        DeclareLaunchArgument("slam_params", default_value=params, description="slam_toolbox's parameters"),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(slam, "launch", "online_async_launch.py")),
            launch_arguments={"slam_params_file": LaunchConfiguration("slam_params"),
                              "use_sim_time": "false", "autostart": "true"}.items()),
    ])
