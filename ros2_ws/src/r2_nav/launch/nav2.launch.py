# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The Nav2 tier (Pi 5 and sim only): Nav2's planner, controller (Regulated Pure Pursuit), behaviours,
navigators, waypoint follower and collision monitor, with our config/nav2_params.yaml. It needs slam_toolbox
running (the map and map -> odom). Starts nothing on a profile without nav2 (the Pi 4) or when Nav2 is
not installed (setup_r2_brain.sh installs it on the Pi 5): the light tier (map_nav's A*) carries on.

    ros2 launch r2_nav nav2.launch.py           # the bringup includes it with slam on and the nav2 tier

Nav2 never publishes the feet: its chain ends at /nav2/cmd_vel (r2_nav/nav2_plan.py), which the navigator
reads; only the navigator drives the feet.
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration

from r2_nav.nav2_launch import nav2_actions
from r2_sensors.hardware import capabilities, detect_profile


def _nav2(context):
    return nav2_actions(capabilities(detect_profile()), LaunchConfiguration("use_sim_time").perform(context).lower() == "true")


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument("use_sim_time", default_value="false",
                              description="true only with a /clock (as slam.launch.py)"),
        OpaqueFunction(function=_nav2),
    ])
