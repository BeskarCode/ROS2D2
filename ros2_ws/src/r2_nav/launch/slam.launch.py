# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""slam_toolbox with our config: builds a map from /scan, or localizes R2 on a saved one. It publishes
/map and the map -> odom transform. Starts nothing with slam:=off or when slam_toolbox is not installed.

    ros2 launch r2_nav slam.launch.py slam:=mapping
    ros2 launch r2_nav slam.launch.py slam:=localize map:=casa       # ~/.config/ros2d2/maps/casa.{posegraph,data}

Save the map being built with:
    ros2 service call /slam_toolbox/serialize_map slam_toolbox/srv/SerializePoseGraph \
        "{filename: '/home/<user>/.config/ros2d2/maps/casa'}"
"""

import os

from ament_index_python.packages import PackageNotFoundError, get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, EmitEvent, LogInfo, OpaqueFunction, RegisterEventHandler
from launch.events import matches_action
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import LifecycleNode
from launch_ros.event_handlers import OnStateTransition
from launch_ros.events.lifecycle import ChangeState
from lifecycle_msgs.msg import Transition
from r2_nav.slam_plan import map_base, slam_plan
from r2_sensors.hardware import capabilities, detect_profile


def _has(package):
    try:
        get_package_share_directory(package)
        return True
    except PackageNotFoundError:
        return False


def _slam(context):
    mode = LaunchConfiguration("slam").perform(context)
    name = LaunchConfiguration("map").perform(context)
    use_sim_time = LaunchConfiguration("use_sim_time").perform(context).lower() == "true"
    has_pkg = _has("slam_toolbox")
    if mode != "off" and not has_pkg:
        return [LogInfo(msg="slam_toolbox is not installed: no map (setup_r2_brain.sh installs it)")]
    base = map_base(name) if mode == "localize" else ""
    config_dir = os.path.join(get_package_share_directory("r2_nav"), "config")
    actions = []
    for node in slam_plan(mode, base, has_pkg, capabilities(detect_profile()), use_sim_time, config_dir):
        # slam_toolbox is a lifecycle node: a plain Node stays unconfigured and publishes nothing.
        # We configure and activate it here (as the package's own launch does), with no Nav2
        # lifecycle manager (use_lifecycle_manager: false), which the Pi 4 does not have.
        slam = LifecycleNode(package=node["package"], executable=node["executable"],
                             name="slam_toolbox", namespace="", output="screen", parameters=node["params"])
        configure = EmitEvent(event=ChangeState(lifecycle_node_matcher=matches_action(slam),
                                                transition_id=Transition.TRANSITION_CONFIGURE))
        activate = RegisterEventHandler(OnStateTransition(
            target_lifecycle_node=slam, start_state="configuring", goal_state="inactive",
            entities=[LogInfo(msg="slam_toolbox activating"),
                      EmitEvent(event=ChangeState(lifecycle_node_matcher=matches_action(slam),
                                                  transition_id=Transition.TRANSITION_ACTIVATE))]))
        actions += [slam, configure, activate]
    return actions


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument("slam", default_value="off", choices=["off", "mapping", "localize"],
                              description="off: nothing; mapping: build a map; localize: on the saved map 'map'"),
        DeclareLaunchArgument("map", default_value="",
                              description="saved map name (~/.config/ros2d2/maps/<name>), for slam:=localize"),
        DeclareLaunchArgument("use_sim_time", default_value="false",
                              description="true only with a /clock (slam_toolbox's own launch defaults to true)"),
        OpaqueFunction(function=_slam),
    ])
