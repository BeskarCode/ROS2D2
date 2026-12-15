# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The Nav2 tier (Pi 5 and sim only): Nav2's planner, controller (Regulated Pure Pursuit), behaviours,
navigators, waypoint follower and collision monitor, with our config/nav2_params.yaml. It needs slam_toolbox
running (the map and map -> odom). Starts nothing on a profile without nav2 (the Pi 4) or when Nav2 is
not installed (setup_r2_brain.sh installs it on the Pi 5): the light tier (map_nav's A*) carries on.

    ros2 launch r2_nav nav2.launch.py           # the bringup includes it with slam on and the nav2 tier

Nav2 never publishes the feet: its chain ends at /nav2/cmd_vel (r2_nav/nav2_plan.py), which the navigator
reads; only the navigator drives the feet.
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, LogInfo, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from r2_nav.nav2_plan import EXECUTABLES, REMAPPED_NODES, nav2_plan, twist_stamped
from r2_nav.profile import nav2_installed
from r2_sensors.hardware import capabilities, detect_profile


def _nav2(context):
    caps = capabilities(detect_profile())
    if not caps.get("nav2"):
        return [LogInfo(msg="Nav2: not on this hardware profile (light tier)")]
    distro = os.environ.get("ROS_DISTRO", "jazzy")
    plan = nav2_plan(caps, nav2_installed(), distro)
    if plan is None:
        return [LogInfo(msg="Nav2 is not installed: light tier (setup_r2_brain.sh installs it)")]
    params_file = os.path.join(get_package_share_directory("r2_nav"), "config", "nav2_params.yaml")
    use_sim_time = LaunchConfiguration("use_sim_time").perform(context).lower() == "true"
    remaps = list(plan["remaps"].items())
    # twist_stamped(distro): the same call nav.launch.py makes for the navigator, which reads /nav2/cmd_vel
    actions = [LogInfo(msg=f"Nav2 tier: {'TwistStamped' if twist_stamped(distro) else 'Twist'} on /nav2/cmd_vel")]
    for name in plan["nodes"]:
        package, executable = EXECUTABLES[name]
        # the distro's Twist type after the YAML (which carries Jazzy's false), so it wins
        params = [params_file, {"use_sim_time": use_sim_time}, plan["params"].get(name, {})]
        actions.append(Node(package=package, executable=executable, name=name, output="screen",
                            parameters=params,
                            # controller and behaviours publish a relative cmd_vel: to the raw topic, which
                            # collision_monitor reads (its own topics are parameters, no remap)
                            remappings=remaps if name in REMAPPED_NODES else []))
    return actions


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument("use_sim_time", default_value="false",
                              description="true only with a /clock (as slam.launch.py)"),
        OpaqueFunction(function=_nav2),
    ])
