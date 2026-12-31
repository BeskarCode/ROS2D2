# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The navigator, the follow node and the wander node (Patrol and Free roam's head) (one drives per mode) (the simulation and the main launch include it),
and on the droid the dead reckoning that gives them /odom (the simulator brings its own).

    ros2 launch r2_nav nav.launch.py                       # droid
    ros2 launch r2_nav nav.launch.py dead_reckoning:=false # the simulation
    ros2 launch r2_nav nav.launch.py map_nav:=true         # with slam: Go to a point on the map, route Patrol
"""

import os

from ament_index_python.packages import PackageNotFoundError, get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration, NotSubstitution, PythonExpression
from launch_ros.actions import Node
from r2_nav.nav2_plan import twist_stamped


def _has(package):
    try:
        get_package_share_directory(package)
        return True
    except PackageNotFoundError:
        return False


def generate_launch_description():
    default = os.path.join(get_package_share_directory("r2_nav"), "config", "nav.yaml")
    # laser odometry for the dead reckoning, when setup_r2_brain.sh could build it
    rf2o = [Node(package="rf2o_laser_odometry", executable="rf2o_laser_odometry_node", name="rf2o_laser_odometry",
                 output="screen", condition=IfCondition(LaunchConfiguration("dead_reckoning")),
                 parameters=[{"laser_scan_topic": "/scan", "odom_topic": "/odom_rf2o",
                              "publish_tf": False,           # odom -> base_link comes from the dead reckoning
                              "base_frame_id": "base_link", "odom_frame_id": "odom",
                              "init_pose_from_topic": "", "freq": 10.0}],
                 # rf2o logs every scan at INFO (and "Waiting for laser_scans" at WARN, 10 a second,
                 # with the lidar unplugged): that filled the journal and cost CPU on the Pi
                 arguments=["--ros-args", "--log-level", "rf2o_laser_odometry:=error"])] if _has("rf2o_laser_odometry") else []
    return LaunchDescription([
        # nav_config, not config: a parent launch's own "config" argument would leak into it
        DeclareLaunchArgument("nav_config", default_value=default,
                              description="nav.yaml (the one in ~/.config/ros2d2 wins if it exists)"),
        DeclareLaunchArgument("dead_reckoning", default_value="true",
                              description="true: /odom from what went to the Mega + the IMU (false in the simulation)"),
        DeclareLaunchArgument("map_nav", default_value="false",
                              description="true: the map planner (map_nav), with slam on"),
        # what map_nav says about slam (the bringup's own slam / map arguments, when it has them)
        DeclareLaunchArgument("slam", default_value="off", description="slam mode: off, mapping or localize"),
        DeclareLaunchArgument("map", default_value="", description="the map localized in (slam:=localize)"),
        # the navigator, follow and wander (the head of Patrol and Free roam; the navigator is their
        # legs) share one process (NAV-11): one Python, rclpy and numpy instead of three, ~70 MB less
        # on the Pi; each node keeps its name. respawn: an error in one of them would stop the three.
        Node(package="r2_nav", executable="nav", arguments=["navigator", "follow", "wander"],
             # nav2_twist_stamped: the type Nav2's chain publishes on this distro (nav2.launch.py asks the same)
             parameters=[{"config": LaunchConfiguration("nav_config"),
                          "nav2_twist_stamped": twist_stamped(os.environ.get("ROS_DISTRO", "jazzy"))}],
             output="screen",
             respawn=True, respawn_delay=2.0),
        Node(package="r2_nav", executable="dead_reckoning", name="dead_reckoning", output="screen",
             condition=IfCondition(LaunchConfiguration("dead_reckoning"))),
        # the map planner (A* on slam_toolbox's map, the route of Patrol) in a process of its own: a long
        # plan never holds up the navigator's tick. It gives goals, never velocities.
        Node(package="r2_nav", executable="map_nav", name="map_nav", output="screen",
             respawn=True, respawn_delay=2.0, condition=IfCondition(LaunchConfiguration("map_nav")),
             parameters=[{"config": LaunchConfiguration("nav_config"),
                          "slam": LaunchConfiguration("slam"), "map": LaunchConfiguration("map")}]),
        # where R2 is on a saved map: it looks, a person confirms. In a process of its own (a search takes seconds)
        Node(package="r2_nav", executable="locate", name="locate", output="screen",
             respawn=True, respawn_delay=2.0,
             condition=IfCondition(PythonExpression(["'", LaunchConfiguration("map_nav"), "'.lower() == 'true' and '",
                                                     LaunchConfiguration("slam"), "' == 'localize'"])),
             parameters=[{"map": LaunchConfiguration("map")}]),
        # Explore's head, with the map planner: it looks at the map and gives the next goal
        Node(package="r2_nav", executable="explore", name="explore", output="screen",
             respawn=True, respawn_delay=2.0, condition=IfCondition(LaunchConfiguration("map_nav")),
             parameters=[{"config": LaunchConfiguration("nav_config"), "slam": LaunchConfiguration("slam")}]),
        # every automatic run recorded (a bag + its summary, Setup -> Runs), in a process of its own
        Node(package="r2_nav", executable="run_recorder", name="run_recorder", output="screen",
             respawn=True, respawn_delay=2.0,
             parameters=[{"sim": NotSubstitution(LaunchConfiguration("dead_reckoning"))}]),
        *rf2o,
    ])
