# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""What slam.launch.py starts: no node, slam_toolbox mapping, or slam_toolbox localizing on a saved map.
Pure (no rclpy, no launch): the launch turns each dict into a LifecycleNode.

Maps live in ~/.config/ros2d2/maps/<name>.{posegraph,data}; slam_toolbox takes the absolute base
path without extension (serialize_map writes <base>.posegraph and <base>.data, localization reads them).
Next to them <name>.start.json ({"x", "y", "th"}, map frame) says where R2 was when the map started:
localization starts R2 there (map_start_pose), or at the map's origin when the file is missing or bad.
"""

import json
import math
import os
import re
import tempfile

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
START_LIMIT_M = 1000.0                 # a start further than this from the origin is not a real one


def map_name_ok(name):
    return isinstance(name, str) and _NAME.fullmatch(name) is not None


def map_base(name, maps_dir=MAPS_DIR):
    """Absolute path of map <name> without extension."""
    if not map_name_ok(name):
        raise ValueError(f"bad map name {name!r}: lower-case letters, digits, '_' and '-', up to 32, "
                         "starting with a letter or digit")
    return os.path.join(os.path.abspath(maps_dir), name)


def _start_path(base):
    return base + ".start.json"


def read_start(base):
    """(x, y, th) of <base>.start.json, or None when it is missing or not three finite numbers in reach."""
    try:
        with open(_start_path(base), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError, RecursionError):     # unreadable, not JSON, nested too deep: as missing
        return None
    if not isinstance(d, dict):
        return None
    out = []
    for k in ("x", "y", "th"):
        v = d.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            return None
        try:
            v = float(v)                              # a huge integer: OverflowError, as missing
        except OverflowError:
            return None
        if not math.isfinite(v):
            return None
        out.append(v)
    if abs(out[0]) > START_LIMIT_M or abs(out[1]) > START_LIMIT_M:
        return None
    return tuple(out)


def write_start(base, pose):
    """Write <base>.start.json in one go (never half a file)."""
    folder = os.path.dirname(base) or "."
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".start-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"x": float(pose[0]), "y": float(pose[1]), "th": float(pose[2])}, f)
            f.write("\n")
        os.replace(tmp, _start_path(base))
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def remove_start(base):
    try:
        os.remove(_start_path(base))
    except FileNotFoundError:
        pass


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
        # R2 starts where the map started (not at the "dock": that applies the last mapping scan's odometry
        # correction to an odometry that restarted at 0)
        overrides["map_start_pose"] = list(read_start(map_base) or (0.0, 0.0, 0.0))
        overrides["map_start_at_dock"] = False
    return [{"package": "slam_toolbox", "executable": executable,
             "params": [os.path.join(config_dir, yaml_name), overrides]}]
