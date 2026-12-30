# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Which brain R2 has, and what that brain is given: the one place that says it (launches, the web
console and setup all ask here, so they always agree).

Profiles: pi4 (Raspberry Pi 4, 4 GB: every mode of today, only Nav2 is left out), pi5_8gb
(Raspberry Pi 5 with 8 GB: everything, finer settings) and sim (a PC or Docker in simulation).

    detect_profile()            pi4 | pi5_8gb | sim
    capabilities(profile)       gates (bool: what can run) and settings (numbers: how fine)

The order: R2_HW_PROFILE in the environment (/etc/default/r2d2, which the service loads), then
`profile:` in ~/.config/ros2d2/hardware.yaml, then the board itself. Any Raspberry Pi that is not a
Pi 5 with 8 GB is pi4, the profile tried on the droid. Something that is not a Pi is sim only when
the service is in simulation mode: a brain in real mode drives real motors, so it gets pi4 too, and
sim (which switches Nav2 on) needs one of those two explicit signals."""
import os
import re
import shlex

import yaml

PROFILES = ("pi4", "pi5_8gb", "sim")
USER_CONFIG = os.path.expanduser("~/.config/ros2d2/hardware.yaml")
SETTINGS = "/etc/default/r2d2"
PI5_MIN_KB = 7 * 1024 * 1024        # MemTotal is under the nominal size: this splits 4 GB from 8 GB

# r2_nav.modes.MODES, copied: r2_nav depends on r2_sensors, not the other way round
# (r2_nav/test/test_hardware_modes.py keeps them in step)
MODES = ("goto", "forward", "patrol", "follow", "free", "come", "gestures", "explore")

_GATES = {"modes": MODES, "face_tracking": True, "slam": True, "waypoint_patrol": True}
_CAPS = {
    "pi4": {**_GATES, "nav2": False, "camera_fps": 15, "detect_width": 320, "face_detect_max_cameras": 4,
            "obstacle_memory_cell_m": 0.10, "nav_rate_hz": 10.0, "obstacle_memory_size_m": 4.0,
            # slam at 0.10 m / 2 s: plan 03 B2 measured localizing over its CPU budget at 0.05 m / 0.5 s
            # and at 0.10 m / 1 s. The planning grid stays 0.10 m (downsample 1): never 0.10 m cells
            # with downsample > 1
            "slam_resolution": 0.10, "slam_min_time_interval": 2.0, "planner_replan_s": 5.0,
            "planner_downsample": 1, "web_3d_quality": "standard",
            # also from B2's fallback: shorter range, rarer map updates, a smaller mapping scan buffer
            "slam_max_laser_range": 6.0, "slam_map_update_interval": 20.0, "slam_scan_buffer_size": 5},
    "pi5_8gb": {**_GATES, "nav2": True, "camera_fps": 30, "detect_width": 480, "face_detect_max_cameras": 4,
                "obstacle_memory_cell_m": 0.05, "nav_rate_hz": 20.0, "obstacle_memory_size_m": 6.0,
                "slam_resolution": 0.05, "slam_min_time_interval": 0.2, "planner_replan_s": 2.0,
                "planner_downsample": 1, "web_3d_quality": "high",
                # B1's slam (the shipped YAMLs' values): the Pi 5 has the CPU for it (B2)
                "slam_max_laser_range": 8.0, "slam_map_update_interval": 5.0, "slam_scan_buffer_size": 10},
    "sim": {**_GATES, "nav2": True, "camera_fps": 15, "detect_width": 320, "face_detect_max_cameras": 4,
            "obstacle_memory_cell_m": 0.05, "nav_rate_hz": 10.0, "obstacle_memory_size_m": 4.0,
            "slam_resolution": 0.05, "slam_min_time_interval": 0.5, "planner_replan_s": 5.0,
            "planner_downsample": 2, "web_3d_quality": "high",
            # the Pi 4's range/update/buffer, as the sim had them since B2 (the map bench relies on it)
            "slam_max_laser_range": 6.0, "slam_map_update_interval": 20.0, "slam_scan_buffer_size": 5},
}


def capabilities(profile):
    if profile not in _CAPS:
        raise ValueError(f"unknown hardware profile {profile!r}: one of {', '.join(PROFILES)}")
    return dict(_CAPS[profile])


def read_model(path="/proc/device-tree/model"):
    try:
        with open(path, "rb") as f:
            return f.read().replace(b"\0", b"").decode("utf-8", "replace").strip()
    except OSError:
        return ""


def read_mem_total_kb(path="/proc/meminfo"):
    try:
        with open(path, encoding="utf-8") as f:
            m = re.search(r"^MemTotal:\s*(\d+)\s*kB", f.read(), re.M)
    except OSError:
        return None
    return int(m.group(1)) if m else None


def sim_mode_of(text):
    """True when the last R2D2_ARGS= line has sim:=true: r2_web.mode_api.mode_of's rule (no file =
    the droid), copied because r2_sensors cannot import r2_web (r2_web/test/test_mode_api.py checks)."""
    args = []
    for line in (text or "").splitlines():
        line = line.strip()
        if line.startswith("R2D2_ARGS="):
            try:
                v = shlex.split(line[len("R2D2_ARGS="):])
            except ValueError:
                v = []
            args = " ".join(v).split()
    return any(a.lower() == "sim:=true" for a in args)


def _read_text(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def _override(env, config):
    """(profile, source) from R2_HW_PROFILE or hardware.yaml; a value that is not a profile is ignored."""
    v = (env or {}).get("R2_HW_PROFILE")
    if v:
        if v in PROFILES:
            return v, "env"
        print(f"[hardware] R2_HW_PROFILE={v!r} is not one of {', '.join(PROFILES)}: ignored")
    try:
        with open(config, encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
    except (OSError, yaml.YAMLError):
        data = {}
    v = data.get("profile") if isinstance(data, dict) else None
    if v:
        if v in PROFILES:
            return v, "config"
        print(f"[hardware] profile {v!r} in {config} is not one of {', '.join(PROFILES)}: ignored")
    return None, None


def _detect(model, mem_kb, settings_path):
    if "Raspberry Pi" in model:
        if ("Raspberry Pi 5" in model or "Compute Module 5" in model) and mem_kb is not None and mem_kb >= PI5_MIN_KB:
            return "pi5_8gb"
        return "pi4"            # Pi 4 with any RAM, CM4, a smaller Pi 5, an unknown Pi: the careful choice
    return "sim" if sim_mode_of(_read_text(settings_path)) else "pi4"


def hardware_info(env=os.environ, config=USER_CONFIG, model_path="/proc/device-tree/model",
                  meminfo_path="/proc/meminfo", settings_path=SETTINGS):
    model, mem_kb = read_model(model_path), read_mem_total_kb(meminfo_path)
    profile, source = _override(env, config)
    if not profile:
        profile, source = _detect(model, mem_kb, settings_path), "detected"
    return {"profile": profile, "model": model, "mem_total_kb": mem_kb, "source": source,
            "capabilities": capabilities(profile)}


def detect_profile(env=os.environ, config=USER_CONFIG, model_path="/proc/device-tree/model",
                   meminfo_path="/proc/meminfo", settings_path=SETTINGS):
    return hardware_info(env, config, model_path, meminfo_path, settings_path)["profile"]
