# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Hardware profile settings for the navigation: the Pi 4 is the default, the Pi 5 only finer."""
import numpy as np
import pytest

from r2_nav.modes import MODES
from r2_nav.obstacle_memory import ObstacleMemory
from r2_nav.profile import PI4_SETTINGS, mode_refusal, nav_settings, nav_tier
from r2_sensors.hardware import capabilities


def test_pi4_keeps_every_existing_mode_and_waypoint_patrol():
    assert all(mode_refusal(m, capabilities("pi4")) is None for m in MODES)
    assert mode_refusal("patrol", capabilities("pi4"), with_route=True) is None


def test_empty_caps_refuse_no_mode_and_give_no_nav2():          # hardware.py unknown or not answering
    assert all(mode_refusal(m, {}) is None for m in MODES) and mode_refusal("patrol", {}, with_route=True) is None
    assert nav_tier({}, has_nav2=True) == "light" and nav_tier({"nav2": "yes"}, has_nav2=True) == "light"


def test_waypoint_patrol_refused_only_when_the_hardware_says_so():
    assert mode_refusal("patrol", {"waypoint_patrol": False}, with_route=True) == "waypoint patrol needs slam on this hardware"
    assert mode_refusal("patrol", {"slam": False}, with_route=True) == "waypoint patrol needs slam on this hardware"
    assert mode_refusal("patrol", {"waypoint_patrol": False}) is None            # the wander patrol is never refused


@pytest.mark.parametrize("profile,tier", [("pi4", "light"), ("pi5_8gb", "nav2"), ("sim", "nav2")])
def test_tier_per_profile(profile, tier):
    assert nav_tier(capabilities(profile), has_nav2=True) == tier


def test_nav2_not_installed_falls_back_to_light():
    assert nav_tier(capabilities("pi5_8gb"), has_nav2=False) == "light"


def test_pi5_is_only_finer_never_required():
    p4, p5 = nav_settings(capabilities("pi4")), nav_settings(capabilities("pi5_8gb"))
    assert p4 == PI4_SETTINGS == {"rate_hz": 10.0, "memory_cell_m": 0.10, "memory_size_m": 4.0, "replan_s": 5.0, "downsample": 2}
    assert p5["memory_cell_m"] < p4["memory_cell_m"] and p5["rate_hz"] >= p4["rate_hz"]
    assert nav_settings({}) == PI4_SETTINGS


def test_a_missing_key_takes_the_pi4_value():
    s = nav_settings({"nav_rate_hz": 20.0})
    assert s["rate_hz"] == 20.0 and s["memory_cell_m"] == PI4_SETTINGS["memory_cell_m"]


def test_light_can_be_forced_but_nav2_cannot():
    assert nav_tier(capabilities("sim"), forced="light", has_nav2=True) == "light"
    assert nav_tier(capabilities("pi4"), forced="nav2", has_nav2=True) == "light"


@pytest.mark.parametrize("profile", ["pi4", "pi5_8gb"])
def test_obstacle_memory_works_with_each_profile(profile):
    s = nav_settings(capabilities(profile))
    m = ObstacleMemory(s["memory_size_m"], s["memory_cell_m"])
    m.add(0.0, (0, 0, 0), np.array([[0.5, 0.0]]))
    assert len(m.points(1.0, (0, 0, 0))) == 1


def test_the_navigator_takes_its_memory_size_from_the_profile():
    from r2_nav.nav_core import Navigator, parse_nav
    nav = Navigator(parse_nav(""), {}, nav_settings(capabilities("pi5_8gb")))
    assert nav.memory.cell == pytest.approx(0.05) and nav.memory.size == pytest.approx(6.0)
    nav = Navigator(parse_nav(""), {})
    assert nav.memory.cell == pytest.approx(0.10) and nav.memory.size == pytest.approx(4.0)
