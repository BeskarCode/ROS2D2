# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""slam_toolbox with our config: builds a map from /scan, or localizes R2 on a saved one. It publishes
/map and the map -> odom transform. Starts nothing with slam:=off or when slam_toolbox is not installed.

    ros2 launch r2_nav slam.launch.py slam:=mapping
    ros2 launch r2_nav slam.launch.py slam:=localize map:=casa       # ~/.config/ros2d2/maps/casa.{posegraph,data}

Save the map being built with:
    ros2 service call /slam_toolbox/serialize_map slam_toolbox/srv/SerializePoseGraph \
        "{filename: '/home/<user>/.config/ros2d2/maps/casa'}"
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration

from r2_nav.map_launch import slam_actions


def _slam(context):
    mode, name, use_sim_time = (LaunchConfiguration(k).perform(context) for k in ("slam", "map", "use_sim_time"))
    return slam_actions(mode, name, use_sim_time.lower() == "true")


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
