# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""What nav2.launch.py starts: Nav2's servers (Pi 5 and sim only), or nothing.
Pure (no rclpy, no launch): the launch turns the plan into Nodes.

Nav2 never drives the feet. Its chain ends at NAV2_CMD_TOPIC: controller_server and behavior_server
publish their relative cmd_vel, remapped to NAV2_RAW_TOPIC; collision_monitor reads that and writes
NAV2_CMD_TOPIC (by its own parameters, no remap); the navigator reads NAV2_CMD_TOPIC and stays the only
one that publishes /foot/cmd_vel. The map and map -> odom come from slam_toolbox (no map_server, no
amcl); the ramps are the navigator's shape() (no velocity_smoother); the default behaviour tree of
1.3.14 needs no smoother_server, route_server nor docking_server.
"""

NAV2_CMD_TOPIC = "/nav2/cmd_vel"          # the end of Nav2's chain: what the navigator reads
NAV2_RAW_TOPIC = "/nav2/cmd_vel_raw"      # controller + behaviours -> collision_monitor

# the nodes that publish a velocity, whose Twist / TwistStamped type follows the distro
STAMPED_NODES = ("controller_server", "behavior_server", "collision_monitor")

# the servers lifecycle_manager_navigation brings up, in its node_names order (04 section 5.2 and 5.4)
_SERVERS = ("controller_server", "planner_server", "behavior_server", "bt_navigator", "waypoint_follower",
            "collision_monitor")
MANAGER = "lifecycle_manager_navigation"

# the nodes that publish a relative cmd_vel (remapped in the launch, not a parameter)
REMAPPED_NODES = ("controller_server", "behavior_server")

# node name -> (package, executable), as nav2_bringup's navigation_launch.py @ 1.3.14 starts them
EXECUTABLES = {"controller_server": ("nav2_controller", "controller_server"),
               "planner_server": ("nav2_planner", "planner_server"),
               "behavior_server": ("nav2_behaviors", "behavior_server"),
               "bt_navigator": ("nav2_bt_navigator", "bt_navigator"),
               "waypoint_follower": ("nav2_waypoint_follower", "waypoint_follower"),
               "collision_monitor": ("nav2_collision_monitor", "collision_monitor"),
               MANAGER: ("nav2_lifecycle_manager", "lifecycle_manager")}


def twist_stamped(distro):
    """The type Nav2 publishes velocities with: Twist on Jazzy (Nav2 1.3.14, enable_stamped_cmd_vel
    defaults to false), TwistStamped on anything newer (Lyrical, Nav2 1.5.3: true). The only source of
    the type: nav2.launch.py (the three nodes) and nav.launch.py (the navigator) both ask here."""
    return distro != "jazzy"


def nav2_plan(caps, has_pkg, distro="jazzy"):
    """{"nodes", "remaps", "stamped", "params"} for Nav2, or None when the profile does not run it
    (caps["nav2"]) or it is not installed (has_pkg: nav2_installed())."""
    if not (caps or {}).get("nav2") or not has_pkg:
        return None
    stamped = twist_stamped(distro)
    return {"nodes": [*_SERVERS, MANAGER],
            "remaps": {"cmd_vel": NAV2_RAW_TOPIC},
            "stamped": stamped,
            "params": {node: {"enable_stamped_cmd_vel": stamped} for node in STAMPED_NODES}}
