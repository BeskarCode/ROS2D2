# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""What slam.launch.py starts: no node, slam_toolbox mapping, or slam_toolbox localizing on a saved map.
Pure (no rclpy, no launch): the launch turns each dict into a LifecycleNode.

Maps live in ~/.config/ros2d2/maps/<name>.{posegraph,data}; slam_toolbox takes the absolute base
path without extension (serialize_map writes <base>.posegraph and <base>.data, localization reads them).
"""

import os
import re

MAPS_DIR = os.path.expanduser("~/.config/ros2d2/maps")
_NAME = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}")      # fullmatch: "$" would let "casa\n" in

# the pi4 profile's values (r2_sensors/hardware.py), used when caps does not bring them
_DEFAULT_RESOLUTION = 0.10
_DEFAULT_MIN_TIME_INTERVAL = 2.0
_DEFAULT_MAX_LASER_RANGE = 6.0
_DEFAULT_MAP_UPDATE_INTERVAL = 20.0
_DEFAULT_SCAN_BUFFER_SIZE = 5          # mapping only: localization keeps its YAML's 3

_NODES = {
    "mapping": ("async_slam_toolbox_node", "slam_mapping.yaml"),
    "localize": ("localization_slam_toolbox_node", "slam_localization.yaml"),
}
MODES = ("off", *_NODES)


def map_name_ok(name):
    return isinstance(name, str) and _NAME.fullmatch(name) is not None


def map_base(name, maps_dir=MAPS_DIR):
    """Absolute path of map <name> without extension."""
    if not map_name_ok(name):
        raise ValueError(f"bad map name {name!r}: lower-case letters, digits, '_' and '-', up to 32, "
                         "starting with a letter or digit")
    return os.path.join(os.path.abspath(maps_dir), name)


def slam_plan(mode, map_base, has_pkg, caps=None, use_sim_time=False, config_dir=""):
    """[{"package", "executable", "params": [yaml path, overrides]}] for the slam mode; [] for off
    or without slam_toolbox. localize needs map_base (absolute, no extension): ValueError without it."""
    if mode not in MODES:
        raise ValueError(f"unknown slam mode {mode!r}: one of {', '.join(MODES)}")
    if mode == "off" or not has_pkg:
        return []
    caps = caps or {}
    executable, yaml_name = _NODES[mode]
    overrides = {"resolution": float(caps.get("slam_resolution", _DEFAULT_RESOLUTION)),
                 "minimum_time_interval": float(caps.get("slam_min_time_interval", _DEFAULT_MIN_TIME_INTERVAL)),
                 "max_laser_range": float(caps.get("slam_max_laser_range", _DEFAULT_MAX_LASER_RANGE)),
                 "map_update_interval": float(caps.get("slam_map_update_interval", _DEFAULT_MAP_UPDATE_INTERVAL)),
                 # we configure and activate the lifecycle node from our launch: no Nav2 lifecycle manager
                 "use_lifecycle_manager": False,
                 "use_sim_time": bool(use_sim_time)}
    if mode == "mapping":
        overrides["scan_buffer_size"] = int(caps.get("slam_scan_buffer_size", _DEFAULT_SCAN_BUFFER_SIZE))
    if mode == "localize":
        if not map_base:
            raise ValueError("slam localize needs a map (absolute base path without extension)")
        overrides["map_file_name"] = map_base
    return [{"package": "slam_toolbox", "executable": executable,
             "params": [os.path.join(config_dir, yaml_name), overrides]}]
