# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
from pathlib import Path

import pytest
import yaml

from r2_nav.nav2_plan import (EXECUTABLES, NAV2_CMD_TOPIC, NAV2_RAW_TOPIC, REMAPPED_NODES, STAMPED_NODES, nav2_plan,
                              twist_stamped)
from r2_sensors.hardware import capabilities

CONFIG = Path(__file__).parents[1] / "config"


def test_no_nav2_on_the_pi4():
    assert nav2_plan(capabilities("pi4"), True) is None


@pytest.mark.parametrize("profile", ["pi5_8gb", "sim"])
def test_nav2_on_pi5_and_sim_never_publishes_the_feet(profile):
    plan = nav2_plan(capabilities(profile), True)
    assert {"controller_server", "bt_navigator", "waypoint_follower", "collision_monitor"} <= set(plan["nodes"])
    assert "/foot/cmd_vel" not in plan["remaps"].values() and plan["remaps"]["cmd_vel"] == NAV2_RAW_TOPIC
    assert not {"amcl", "map_server", "velocity_smoother", "docking_server"} & set(plan["nodes"])


def test_missing_package_falls_back_to_light():
    assert nav2_plan(capabilities("pi5_8gb"), False) is None


@pytest.mark.parametrize("distro,stamped", [("jazzy", False), ("lyrical", True)])
def test_the_twist_type_follows_the_distro_on_every_node(distro, stamped):
    plan = nav2_plan(capabilities("sim"), True, distro)
    assert twist_stamped(distro) is stamped and plan["stamped"] is stamped
    assert {n: p["enable_stamped_cmd_vel"] for n, p in plan["params"].items()} == {n: stamped for n in STAMPED_NODES}


def test_collision_monitor_reads_raw_and_writes_the_request_topic():
    text = (CONFIG / "nav2_params.yaml").read_text(encoding="utf-8")
    y = yaml.safe_load(text)
    p = y["collision_monitor"]["ros__parameters"]
    assert p["cmd_vel_in_topic"] == NAV2_RAW_TOPIC and p["cmd_vel_out_topic"] == NAV2_CMD_TOPIC
    assert p["polygons"] == ["StopCircle"] and p["StopCircle"]["type"] == "circle" and p["StopCircle"]["radius"] == 0.50
    assert "/foot/cmd_vel" not in text


def test_r2_blocks_replace_the_shipped_ones():                   # 04 section 5.4
    y = yaml.safe_load((CONFIG / "nav2_params.yaml").read_text(encoding="utf-8"))
    fp = y["controller_server"]["ros__parameters"]["FollowPath"]
    assert fp["plugin"] == "nav2_regulated_pure_pursuit_controller::RegulatedPurePursuitController"
    assert fp["regulated_linear_scaling_min_speed"] < fp["desired_linear_vel"] == 0.15
    assert fp["max_angular_accel"] == 0.35 and fp["allow_reversing"] is False
    assert y["local_costmap"]["local_costmap"]["ros__parameters"]["global_frame"] == "odom"
    assert y["global_costmap"]["global_costmap"]["ros__parameters"]["global_frame"] == "map"
    assert not {"amcl", "map_server", "map_saver", "velocity_smoother", "docking_server", "route_server"} & set(y)


def test_the_lifecycle_manager_runs_the_six_servers():          # 04 section 5.2
    plan = nav2_plan(capabilities("sim"), True)
    y = yaml.safe_load((CONFIG / "nav2_params.yaml").read_text(encoding="utf-8"))
    lm = y["lifecycle_manager_navigation"]["ros__parameters"]
    servers = [n for n in plan["nodes"] if n != "lifecycle_manager_navigation"]
    assert plan["nodes"][-1] == "lifecycle_manager_navigation" and lm["autostart"] is True
    assert sorted(lm["node_names"]) == sorted(servers) and len(servers) == 6


def test_every_node_has_an_executable_and_only_the_publishers_are_remapped():
    plan = nav2_plan(capabilities("sim"), True)
    assert set(plan["nodes"]) == set(EXECUTABLES)
    assert set(REMAPPED_NODES) == {"controller_server", "behavior_server"}


LAUNCH = Path(__file__).parents[1] / "launch"


# the navigator subscribes with the type the Nav2 chain publishes (B13)
def test_the_navigator_and_nav2_read_the_type_from_one_place():
    for f in (LAUNCH / "nav.launch.py", LAUNCH.parent / "r2_nav" / "nav2_launch.py"):
        assert "twist_stamped(" in f.read_text(encoding="utf-8"), f
    assert "nav2_twist_stamped" in (LAUNCH / "nav.launch.py").read_text(encoding="utf-8")
