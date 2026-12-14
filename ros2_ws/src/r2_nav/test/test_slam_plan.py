# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
from pathlib import Path

import pytest
import yaml

from r2_nav.slam_plan import map_base, map_name_ok, slam_plan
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
    src = (Path(__file__).parents[1] / "launch" / "slam.launch.py").read_text(encoding="utf-8")
    assert "LifecycleNode(" in src and "TRANSITION_CONFIGURE" in src and "TRANSITION_ACTIVATE" in src
    assert 'name="slam_toolbox"' in src and 'DeclareLaunchArgument("use_sim_time"' in src


@pytest.mark.parametrize("profile", ["pi4", "pi5_8gb", "sim"])
def test_slam_runs_on_every_profile_with_its_rate(profile):
    caps = capabilities(profile)
    m = slam_plan("mapping", "", True, caps)[0]
    assert m["params"][1]["minimum_time_interval"] == caps["slam_min_time_interval"]
    assert m["params"][1]["resolution"] == caps["slam_resolution"]


@pytest.mark.parametrize("name,ok", [("casa", True), ("salon-2", True), ("../x", False), ("A", False), ("", False), ("-x", False),
                                     ("casa\n", False), ("casa\r", False), ("\ncasa", False), ("x" * 32, True), ("x" * 33, False)])
def test_map_names(name, ok):
    assert map_name_ok(name) is ok


def test_map_base_is_absolute_without_extension_and_rejects_bad_names():
    assert map_base("casa", "/tmp/maps") == "/tmp/maps/casa"
    with pytest.raises(ValueError):
        map_base("../x", "/tmp/maps")


def test_without_caps_the_pi4_values():
    p = slam_plan("mapping", "", True, {})[0]["params"][1]
    caps = capabilities("pi4")
    assert (p["minimum_time_interval"], p["resolution"]) == (caps["slam_min_time_interval"], caps["slam_resolution"]) == (2.0, 0.10)


@pytest.mark.parametrize("name", ["slam_mapping.yaml", "slam_localization.yaml"])
def test_shipped_config_has_our_frames(name):
    with open(CONFIG / name, encoding="utf-8") as f:
        p = yaml.safe_load(f)["slam_toolbox"]["ros__parameters"]
    assert (p["odom_frame"], p["map_frame"], p["base_frame"], p["scan_topic"]) == ("odom", "map", "base_link", "/scan")
    assert p["max_laser_range"] == 6.0 and p["resolution"] == 0.05      # 6.0: the Pi 4 fallback (B2)
    assert p["map_update_interval"] == 20.0 and p["scan_buffer_size"] <= 5
    assert p.get("use_map_saver", False) is False                    # save_map needs nav2_map_server: we serialize


def test_localization_config_can_load_a_map():                         # without these keys the map is not loaded
    with open(CONFIG / "slam_localization.yaml", encoding="utf-8") as f:
        p = yaml.safe_load(f)["slam_toolbox"]["ros__parameters"]
    assert "map_file_name" in p and p["map_start_at_dock"] is True and p["mode"] == "localization"
