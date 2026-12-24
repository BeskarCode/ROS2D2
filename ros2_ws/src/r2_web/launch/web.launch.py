# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Web console: rosbridge (ws :9090, only inside the Pi: the pages reach it through the page
server's same-origin relay, ws://<pi>:8080/rosbridge), the page server (http :8080) and web_video_server
(http :8081), which sends the cameras' JPEG pictures to the browser as MJPEG without
re-encoding them: far lighter than passing them through rosbridge.

web_bridge:=rosbridge (default) or foxglove picks the bridge: foxglove_bridge is C++ and passes the
messages on as CDR without turning them into JSON (Live: ~9 % of a Pi 4 core instead of ~40 %); the
pages speak either (www/rosbridge.js asks GET /api/bridge). Only one runs, on the same port.

rosbridge only lets through what the pages use (r2_web/rosbridge_allow.py); foxglove_bridge gets the
same list as regexes (foxglove_parameters). It and rosapi start as
plain nodes, not through rosbridge's XML launch, which cannot pass actions_glob. A rosbridge older
than 2.7.0 would ignore the allow list, so it is not started at all.

    ros2 launch r2_web web.launch.py
    then open http://<pi>:8080/
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, LogInfo, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue

from r2_web.rosbridge_allow import EXTENSIONS, foxglove_parameters, node_parameters, supported, version_of

try:
    from r2_sensors.hardware import capabilities, detect_profile
except ImportError:          # until r2_sensors has hardware.py (plan 02): no extension that needs a capability
    capabilities = detect_profile = None


def _bridge(context):
    caps = capabilities(detect_profile()) if capabilities else {}
    enabled = [k for k in EXTENSIONS if caps.get(k)]
    if LaunchConfiguration("web_bridge").perform(context) == "foxglove":
        # respawn: web_console's watchdog kills a bridge that stopped passing messages
        return [Node(package="foxglove_bridge", executable="foxglove_bridge", name="foxglove_bridge",
                     parameters=[{"port": ParameterValue(LaunchConfiguration("ws_port"), value_type=int),
                                  **foxglove_parameters(enabled)}],
                     respawn=True, output="screen")]
    return _rosbridge(enabled)


def _rosbridge(enabled):
    xml = os.path.join(get_package_share_directory("rosbridge_server"), "package.xml")
    with open(xml, encoding="utf-8") as f:
        version = version_of(f.read())
    if not supported(version):
        v = ".".join(map(str, version))
        return [LogInfo(msg=f"rosbridge {v} has no topics_pub_glob/topics_sub_glob: not started; "
                            "sudo apt-get install --only-upgrade ros-${ROS_DISTRO}-rosbridge-suite")]
    ws, rosapi = node_parameters(enabled=enabled)
    as_str = lambda d: {k: ParameterValue(v, value_type=str) for k, v in d.items()}   # "[...]" is not YAML here
    return [
        # respawn: web_console's watchdog kills a rosbridge that stopped passing messages, and
        # launch starts it again
        Node(package="rosbridge_server", executable="rosbridge_websocket", name="rosbridge_websocket",
             parameters=[{"port": ParameterValue(LaunchConfiguration("ws_port"), value_type=int),
                          "address": "127.0.0.1", "url_path": "/", **as_str(ws)}],
             respawn=True, output="screen"),
        Node(package="rosapi", executable="rosapi_node", name="rosapi",
             parameters=[{**as_str(rosapi), "params_timeout": 5.0}], respawn=True),
    ]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument("http_port", default_value="8080"),
        DeclareLaunchArgument("ws_port", default_value="9090"),
        DeclareLaunchArgument("video_port", default_value="8081"),
        DeclareLaunchArgument("web_bridge", default_value="rosbridge", choices=["foxglove", "rosbridge"],
                              description="the pages' bridge to ROS: foxglove_bridge (C++) or rosbridge"),
        OpaqueFunction(function=_bridge),
        Node(
            package="web_video_server",
            executable="web_video_server",
            name="web_video_server",
            parameters=[{"port": ParameterValue(LaunchConfiguration("video_port"), value_type=int)}],
            output="screen",
        ),
        Node(
            package="r2_web",
            executable="web_console",
            name="web_console",
            parameters=[{"port": ParameterValue(LaunchConfiguration("http_port"), value_type=int),
                         "bridge": LaunchConfiguration("web_bridge")}],
            output="screen",
        ),
    ])
