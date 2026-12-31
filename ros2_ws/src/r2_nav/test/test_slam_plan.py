# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import json
from pathlib import Path

import pytest
import yaml

from r2_nav.slam_plan import map_base, map_name_ok, read_start, slam_plan, write_start
from r2_sensors.hardware import capabilities

CONFIG = Path(__file__).parents[1] / "config"


def test_off_and_missing_package_run_nothing():
    assert slam_plan("off", "", True) == [] and slam_plan("mapping", "", False) == []


def test_mapping_and_localize_pick_their_node_and_file():
    m = slam_plan("mapping", "", True)[0]
    assert m["executable"] == "async_slam_toolbox_node"
    l = slam_plan("localize", "/home/r2/.config/ros2d2/maps/casa", True)[0]
    assert l["executable"] == "localization_slam_toolbox_node" and l["params"][1]["map_file_name"] == "/home/r2/.config/ros2d2/maps/casa"
    with pytest.raises(ValueError):
        slam_plan("localize", "", True)


def test_lifecycle_is_ours_and_sim_time_is_off_by_default():
    p = slam_plan("mapping", "", True)[0]["params"][1]
    assert p["use_lifecycle_manager"] is False and p["use_sim_time"] is False
    assert slam_plan("mapping", "", True, use_sim_time=True)[0]["params"][1]["use_sim_time"] is True


def test_the_launch_configures_and_activates_the_lifecycle_node():   # a plain Node stays unconfigured (04 section 4.3)
    root = Path(__file__).parents[1]
    src = (root / "r2_nav" / "map_launch.py").read_text(encoding="utf-8") + (root / "launch" / "slam.launch.py").read_text(encoding="utf-8")
    assert "LifecycleNode(" in src and "TRANSITION_CONFIGURE" in src and "TRANSITION_ACTIVATE" in src
    assert 'name="slam_toolbox"' in src and 'DeclareLaunchArgument("use_sim_time"' in src


@pytest.mark.parametrize("profile", ["pi4", "pi5_8gb", "sim"])
def test_slam_runs_on_every_profile_with_its_rate(profile):
    caps = capabilities(profile)
    m = slam_plan("mapping", "", True, caps)[0]
    assert m["params"][1]["minimum_time_interval"] == caps["slam_min_time_interval"]
    assert m["params"][1]["resolution"] == caps["slam_resolution"]
    assert m["params"][1]["max_laser_range"] == caps["slam_max_laser_range"]
    assert m["params"][1]["map_update_interval"] == caps["slam_map_update_interval"]
    assert m["params"][1]["scan_buffer_size"] == caps["slam_scan_buffer_size"]
    assert "scan_buffer_size" not in slam_plan("localize", "/m/x", True, caps)[0]["params"][1]


@pytest.mark.parametrize("name,ok", [("casa", True), ("salon-2", True), ("../x", False), ("A", False), ("", False), ("-x", False),
                                     ("casa\n", False), ("casa\r", False), ("\ncasa", False), ("x" * 32, True), ("x" * 33, False)])
def test_map_names(name, ok):
    assert map_name_ok(name) is ok


def test_map_base_is_absolute_without_extension_and_rejects_bad_names():
    assert map_base("casa", "/tmp/maps") == "/tmp/maps/casa"
    with pytest.raises(ValueError):
        map_base("../x", "/tmp/maps")


def test_without_caps_the_pi4_values():
    assert resolved("mapping", {}) == resolved("mapping", capabilities("pi4"))
    assert resolved("localize", {}) == resolved("localize", capabilities("pi4"))
    p = slam_plan("mapping", "", True, {})[0]["params"][1]
    assert (p["minimum_time_interval"], p["resolution"]) == (2.0, 0.10)


def resolved(mode, caps):
    """The full parameter set slam_toolbox gets: the shipped YAML, then our overrides on top."""
    node = slam_plan(mode, "/m/x", True, caps, False, str(CONFIG))[0]
    with open(node["params"][0], encoding="utf-8") as f:
        p = yaml.safe_load(f)["slam_toolbox"]["ros__parameters"]
    return {**p, **node["params"][1]}


# what the pi4 and sim profiles resolved at 1aad186, before the B2 fallback moved into the pi4 row
BEFORE = json.loads((Path(__file__).parent / "data" / "slam_resolved_before_pi5_split.json").read_text(encoding="utf-8"))
# the one change since (B10): localizing starts at map_start_pose (where the map started; the origin with no
# <map>.start.json, as for /m/x here), never at the dock
START = {"map_start_at_dock": False, "map_start_pose": [0.0, 0.0, 0.0]}


def before(key):
    return {**BEFORE[key], **START} if key.endswith("/localize") else BEFORE[key]


@pytest.mark.parametrize("key", sorted(BEFORE))
def test_pi4_and_sim_resolve_exactly_what_they_did(key):
    profile, mode = key.split("/")
    assert resolved(mode, capabilities(profile)) == before(key)


@pytest.mark.parametrize("mode", ["mapping", "localize"])
def test_pi5_gets_the_finer_b1_slam(mode):
    p = resolved(mode, capabilities("pi5_8gb"))
    assert (p["max_laser_range"], p["map_update_interval"], p["resolution"], p["minimum_time_interval"]) == (8.0, 5.0, 0.05, 0.2)
    assert p["scan_buffer_size"] == (10 if mode == "mapping" else 3)      # localization keeps the shipped 3
    rest = lambda d: {k: v for k, v in d.items() if k not in
                      ("max_laser_range", "map_update_interval", "scan_buffer_size", "resolution", "minimum_time_interval")}
    assert rest(p) == rest(before(f"pi4/{mode}"))                         # nothing else differs from the Pi 4


@pytest.mark.parametrize("name", ["slam_mapping.yaml", "slam_localization.yaml"])
def test_shipped_config_has_our_frames(name):
    with open(CONFIG / name, encoding="utf-8") as f:
        p = yaml.safe_load(f)["slam_toolbox"]["ros__parameters"]
    assert (p["odom_frame"], p["map_frame"], p["base_frame"], p["scan_topic"]) == ("odom", "map", "base_link", "/scan")
    assert p["max_laser_range"] == 8.0 and p["resolution"] == 0.05      # B1's values: the profiles override them
    assert p["map_update_interval"] == 5.0
    assert p["scan_buffer_size"] == (10 if name == "slam_mapping.yaml" else 3)
    assert p.get("use_map_saver", False) is False                    # save_map needs nav2_map_server: we serialize


def test_localization_config_can_load_a_map():                         # without these keys the map is not loaded
    with open(CONFIG / "slam_localization.yaml", encoding="utf-8") as f:
        p = yaml.safe_load(f)["slam_toolbox"]["ros__parameters"]
    # slam_toolbox loads no map without a start pose: the YAML has one (R2 where the map started), never the dock
    # (that carries the last mapping scan's odometry correction over to an odometry that restarted at 0)
    assert "map_file_name" in p and p["mode"] == "localization"
    assert p["map_start_at_dock"] is False and p["map_start_pose"] == [0.0, 0.0, 0.0]


def test_localize_starts_where_the_map_started(tmp_path):
    base = str(tmp_path / "casa")
    write_start(base, (-3.0, 0.5, 0.25))
    assert read_start(base) == (-3.0, 0.5, 0.25)
    p = slam_plan("localize", base, True)[0]["params"][1]
    assert p["map_start_pose"] == [-3.0, 0.5, 0.25] and p["map_start_at_dock"] is False


@pytest.mark.parametrize("text", [None, "", "nope", "[1, 2, 3]", '{"x": 1, "y": 2}', '{"x": 1, "y": 2, "th": NaN}',
                                  '{"x": true, "y": 2, "th": 0}', '{"x": "1", "y": 2, "th": 0}',
                                  '{"x": 1e9, "y": 2, "th": 0}', '{"x": 1' + "9" * 400 + ', "y": 2, "th": 0}',
                                  "[" * 100000 + "]" * 100000])
def test_a_missing_or_bad_start_file_starts_at_the_origin(tmp_path, text):
    base = str(tmp_path / "casa")
    if text is not None:
        (tmp_path / "casa.start.json").write_text(text, encoding="utf-8")
    assert read_start(base) is None
    p = slam_plan("localize", base, True)[0]["params"][1]
    assert p["map_start_pose"] == [0.0, 0.0, 0.0] and p["map_start_at_dock"] is False


def test_mapping_has_no_start_pose():
    assert "map_start_pose" not in slam_plan("mapping", "", True)[0]["params"][1]
