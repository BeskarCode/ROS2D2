# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The whole dome tracker demo: cameras -> face detectors -> dome tracker -> Mega bridge,
plus the sensors (their poses from sensors.yaml, and the lidar).

    ros2 launch r2_bringup dome_tracker.launch.py
    ros2 launch r2_bringup dome_tracker.launch.py port:=/dev/ttyACM0
    ros2 launch r2_bringup dome_tracker.launch.py mega:=false   # no Mega plugged in
    ros2 launch r2_bringup dome_tracker.launch.py lidar:=sim    # pretend lidar (none plugged in yet)
    ros2 launch r2_bringup dome_tracker.launch.py pico:=false   # no Pico for the distance sensors
    ros2 launch r2_bringup dome_tracker.launch.py sim:=true     # the whole droid simulated: a room,
                    # pretend sensors and a fake Mega with the real bridge (test navigation safely)
    ros2 launch r2_bringup dome_tracker.launch.py slam:=mapping            # build a map (slam_toolbox)
    ros2 launch r2_bringup dome_tracker.launch.py slam:=localize map:=casa  # localize on the saved map
                    # (both also start the map planner, map_nav; the console sets them: Setup -> System)

The navigator always runs; it only moves the feet while the autonomous mode is on (PS + L2).

Web console (camera, faces, 3D dome, camera and sensor setup) on http://<pi>:8080/ unless web:=false.
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, LogInfo, OpaqueFunction
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PythonExpression
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue

from r2_nav.nav_core import DEFAULTS, NavConfigError, config_path, load_nav
from r2_nav.profile import nav_tier
from r2_sensors.hardware import hardware_info


def share(pkg, *path):
    return os.path.join(get_package_share_directory(pkg), *path)


def _map_tier():
    """nav.yaml's map.tier (the one in ~/.config/ros2d2 wins), "auto" when it cannot be read."""
    try:
        return load_nav(config_path(share("r2_nav", "config", "nav.yaml")))["map"]["tier"]
    except (OSError, NavConfigError):
        return DEFAULTS["map"]["tier"]


def _nav2(context, caps):
    """Nav2 (Pi 5, sim) when slam is on and the nav2 tier applies: profile, nav.yaml map.tier, installed."""
    if LaunchConfiguration("slam").perform(context) == "off":
        return []
    if nav_tier(caps, forced=_map_tier()) != "nav2":
        return []
    return [IncludeLaunchDescription(PythonLaunchDescriptionSource(share("r2_nav", "launch", "nav2.launch.py")))]


def generate_launch_description():
    hw = hardware_info()        # r2_sensors.hardware: what each part of R2 is given on this board
    return LaunchDescription([
        LogInfo(msg=f"hardware profile: {hw['profile']} ({hw['source']}; "
                    f"{hw['model'] or 'not a Raspberry Pi'}, MemTotal {hw['mem_total_kb']} kB)"),
        DeclareLaunchArgument("port", default_value="/dev/r2-mega", description="Mega serial port"),
        DeclareLaunchArgument("mega", default_value="true", description="Start the Mega bridge"),
        DeclareLaunchArgument("web", default_value="true", description="Start the web console"),
        DeclareLaunchArgument("lidar", default_value="auto", choices=["auto", "sim", "off"],
                              description="auto: the real lidar if plugged in; sim: a pretend one; off"),
        DeclareLaunchArgument("pico", default_value="true",
                              description="Start the bridge to the Pico that reads the distance sensors"),
        DeclareLaunchArgument("sim", default_value="false",
                              description="true: simulated room, sensors and Mega (no real Mega bridge)"),
        DeclareLaunchArgument("slam", default_value="off", choices=["off", "mapping", "localize"],
                              description="off: no map; mapping: build one; localize: on the saved map 'map'"),
        DeclareLaunchArgument("map", default_value="",
                              description="saved map name (~/.config/ros2d2/maps/<name>), for slam:=localize"),
        DeclareLaunchArgument("web_bridge", default_value="rosbridge", choices=["foxglove", "rosbridge"],
                              description="the console's bridge to ROS (r2_web/launch/web.launch.py)"),
        DeclareLaunchArgument("imu_impl", default_value="cpp", choices=["python", "cpp"],
                              description="The IMU node: cpp (r2_imu_bno085_cpp, 2 % CPU on the Pi 4) or python (r2_imu_bno085, 10 %)"),

        IncludeLaunchDescription(PythonLaunchDescriptionSource(
            share("r2_camera", "launch", "cameras.launch.py"))),
        IncludeLaunchDescription(PythonLaunchDescriptionSource(
            share("r2_vision", "launch", "face_detectors.launch.py"))),
        Node(
            package="r2_vision",
            executable="color_marker",
            name="color_marker",
            # if it dies, launch starts it again after 2 s (as nav.launch.py); the Mega's own watchdog
            # has already stopped the droid, and nothing resumes until the Mega or the controller says so
            respawn=True, respawn_delay=2.0,
            output="screen",
            # follow-a-colour needs the real cameras
            condition=IfCondition(PythonExpression(["'", LaunchConfiguration("sim"), "'.lower() != 'true'"])),
        ),
        IncludeLaunchDescription(PythonLaunchDescriptionSource(
            share("r2_sensors", "launch", "sensors.launch.py")),
            # in the simulation the room provides the lidar (/scan_raw)
            launch_arguments={"lidar": PythonExpression(["'off' if '", LaunchConfiguration("sim"),
                                                         "'.lower() == 'true' else '", LaunchConfiguration("lidar"), "'"])}.items()),
        IncludeLaunchDescription(PythonLaunchDescriptionSource(share("r2_nav", "launch", "nav.launch.py")),
                                 # the simulated room publishes /odom itself; the droid needs the dead reckoning
                                 launch_arguments={"dead_reckoning": PythonExpression(
                                     ["'false' if '", LaunchConfiguration("sim"), "'.lower() == 'true' else 'true'"]),
                                     # the map planner runs whenever slam does
                                     "map_nav": PythonExpression(["'", LaunchConfiguration("slam"), "' != 'off'"]),
                                     "slam": LaunchConfiguration("slam"),
                                     "map": LaunchConfiguration("map")}.items()),
        # slam_toolbox (map -> odom): nothing new with slam:=off
        IncludeLaunchDescription(PythonLaunchDescriptionSource(share("r2_nav", "launch", "slam.launch.py")),
                                 launch_arguments={"slam": LaunchConfiguration("slam"),
                                                   "map": LaunchConfiguration("map")}.items(),
                                 condition=IfCondition(PythonExpression(["'", LaunchConfiguration("slam"), "' != 'off'"]))),
        # Nav2 (Pi 5 and sim, with slam on): its chain ends at /nav2/cmd_vel, never at the feet
        OpaqueFunction(function=_nav2, args=[hw["capabilities"]]),
        IncludeLaunchDescription(PythonLaunchDescriptionSource(share("r2_sim", "launch", "sim.launch.py")),
                                 condition=IfCondition(LaunchConfiguration("sim"))),
        Node(
            package="r2_dome_tracker",
            executable="dome_tracker",
            name="dome_tracker",
            # if it dies, launch starts it again after 2 s (as nav.launch.py); the Mega's own watchdog
            # has already stopped the droid, and nothing resumes until the Mega or the controller says so
            respawn=True, respawn_delay=2.0,
            parameters=[
                share("r2_dome_tracker", "config", "dome_tracker.yaml"),
                # No Mega: the real dome cannot turn, so close the loop in simulation
                {"simulate": ParameterValue(PythonExpression(
                    ["'", LaunchConfiguration("mega"), "'.lower() != 'true'"]), value_type=bool)},
            ],
            output="screen",
        ),
        Node(
            package="r2_shadow_bridge",
            executable="mega_bridge",
            name="mega_bridge",
            # no respawn here, unlike the others: the Mega keeps an automatic mode on when the Pi goes
            # quiet (it only stops the feet after 300 ms), so a bridge that came back by itself would
            # drive again with no new order from the controller. If it dies, the droid stays still.
            parameters=[{"port": LaunchConfiguration("port")}],
            output="screen",
            # the simulation brings its own bridge, on the fake Mega's pty
            condition=IfCondition(PythonExpression(["'", LaunchConfiguration("mega"), "'.lower() == 'true' and '",
                                                    LaunchConfiguration("sim"), "'.lower() != 'true'"])),
        ),
        Node(
            package="r2_pico_bridge",
            executable="pico_bridge",
            name="pico_bridge",
            # if it dies, launch starts it again after 2 s (as nav.launch.py); the Mega's own watchdog
            # has already stopped the droid, and nothing resumes until the Mega or the controller says so
            respawn=True, respawn_delay=2.0,
            output="screen",
            # the simulation publishes its own /range/<name>
            condition=IfCondition(PythonExpression(["'", LaunchConfiguration("pico"), "'.lower() == 'true' and '",
                                                    LaunchConfiguration("sim"), "'.lower() != 'true'"])),
        ),
        # the BNO085 IMU, always the real board, also in the simulation (to see it and level it there;
        # nothing in the simulation uses it): with no board its /imu/status says "not connected" and the
        # console's Setup → IMU can still set it up. Never a pretend IMU here: it looked like the real one
        # the C++ node (r2_imu_bno085_cpp) by default, imu_impl:=python the Python one: the same topics,
        # services and settings
        Node(
            package=PythonExpression(["'r2_imu_bno085_cpp' if '", LaunchConfiguration("imu_impl"),
                                      "' == 'cpp' else 'r2_imu_bno085'"]),
            executable="bno085_node",
            name="imu",
            # if it dies, launch starts it again after 2 s (as nav.launch.py); the Mega's own watchdog
            # has already stopped the droid, and nothing resumes until the Mega or the controller says so
            respawn=True, respawn_delay=2.0,
            output="screen",
            parameters=[share("r2_imu_bno085", "config", "imu.yaml")],
        ),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(share("r2_web", "launch", "web.launch.py")),
            launch_arguments={"web_bridge": LaunchConfiguration("web_bridge")}.items(),
            condition=IfCondition(LaunchConfiguration("web"))),
    ])
