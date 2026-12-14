# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""What the navigation takes from the hardware profile (r2_sensors.hardware owns the profiles).

The Pi 4 is the default: every mode works there, and a profile that is unknown or does not answer
gets the Pi 4's settings. The Pi 5 is only finer (a faster tick, a finer obstacle memory), never
required. Nav2 only runs when the profile says so AND it is installed (it fails closed); the modes
of today are never refused (they fail open)."""

PI4_SETTINGS = {"rate_hz": 10.0, "memory_cell_m": 0.10, "memory_size_m": 4.0, "replan_s": 5.0, "downsample": 1}
_KEYS = {"rate_hz": "nav_rate_hz", "memory_cell_m": "obstacle_memory_cell_m", "memory_size_m": "obstacle_memory_size_m",
         "replan_s": "planner_replan_s", "downsample": "planner_downsample"}
WAYPOINT_NEEDS_SLAM = "waypoint patrol needs slam on this hardware"


def nav_settings(caps):
    """The navigation's settings from capabilities(); a key caps does not have takes the Pi 4's."""
    caps = caps or {}
    return {k: caps.get(key, PI4_SETTINGS[k]) for k, key in _KEYS.items()}


def mode_refusal(mode, caps, with_route=False):
    """Why this mode cannot run on this hardware, or None. Only Patrol along a route (it needs a
    map) can be refused, and only when the hardware says no to it; Patrol without a route is the
    wander patrol and always runs."""
    caps = caps or {}
    if with_route and mode == "patrol" and (caps.get("waypoint_patrol") is False or caps.get("slam") is False):
        return WAYPOINT_NEEDS_SLAM
    return None


def nav2_installed():
    """True when Nav2's navigator is installed (nav2_bt_navigator; nav2_bringup is not installed on
    the Pi: it pulls in Gazebo)."""
    try:
        from ament_index_python.packages import PackageNotFoundError, get_package_share_directory
    except ImportError:
        return False
    try:
        get_package_share_directory("nav2_bt_navigator")
    except PackageNotFoundError:
        return False
    return True


def nav_tier(caps, forced=None, has_nav2=None):
    """"nav2" only when the profile says nav2 is True, it is not forced "light" (nav.yaml map.tier)
    and Nav2 is installed (has_nav2; None: look). Anything else is "light"."""
    caps = caps or {}
    if caps.get("nav2") is not True or forced == "light":
        return "light"
    if has_nav2 is None:
        has_nav2 = nav2_installed()
    return "nav2" if has_nav2 else "light"
