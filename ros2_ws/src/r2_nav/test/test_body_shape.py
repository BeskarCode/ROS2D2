# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""nav.yaml's body block: R2's real shape (72 cm between the feet, its body 63 cm ahead of the axle)
instead of the safety circle all round. Straight on it needs its own width; turning on the spot, the
whole circle; and turning while it drives must not swing the body into anything."""
import math
import os

import numpy as np
import pytest

from r2_nav.nav_core import (NavConfigError, Navigator, body_error, choose_heading, corridor, in_the_way, parse_nav,
                             stop_distances, swing_free)
from r2_sensors.config import load_sensors

SENSORS = load_sensors(os.path.join(os.path.dirname(__file__), "..", "..", "r2_sensors", "test", "sensors_tests.yaml"))
BODY = "body: {front: 0.63, front_half_width: 0.25, feet_front: 0.18, feet_back: 0.18, margin: 0.08}\n"
YAML = "safety_radius: 0.71\nturn_room: 0.68\nslow_from: 0.4\n" + BODY


def shape_cfg(**over):
    return dict(parse_nav(YAML), **over)


def clear():
    return dict({n: None for n in SENSORS if n != "lidar"}, tof_floor=0.28 / math.sin(math.radians(40)))


def door(width, x=0.9, depth=0.1):
    """Lidar points of a wall across at x with a gap `width` in the middle."""
    ys = [width / 2 + 0.02 * i for i in range(60)]
    return [(x + dx, s * y) for dx in (0.0, depth) for y in ys for s in (1, -1)]


def test_without_a_body_block_nothing_changes():
    c = parse_nav("")
    assert c["body"] is None and parse_nav("body: null")["body"] is None
    assert corridor(c) == pytest.approx(0.52)
    assert in_the_way([(0.1, 0.45)], c) is not None and in_the_way([(0.1, 0.53)], c) is None


@pytest.mark.parametrize("bad,word", [
    ("body: 3", "body"), ("body: {front: 0.63}", "body"), ("body: {front: .nan, front_half_width: 0.25, feet_front: 0.18, feet_back: 0.18, margin: 0.08}", "body.front"),
    (YAML + "x: 1", "x"), (YAML.replace("margin", "margen"), "body.margen"),
    (YAML.replace("safety_radius: 0.71", "safety_radius: 0.60"), "safety_radius"),      # its own front would be outside
    (YAML.replace("turn_room: 0.68", "turn_room: 0.50"), "turn_room")])                 # the body sweeps 0.63
def test_a_wrong_body_block_is_refused(bad, word):
    with pytest.raises(NavConfigError, match=word):
        parse_nav(bad)


def test_live_changes_are_checked_against_the_body():
    assert body_error(shape_cfg()) is None
    assert "turn_room" in body_error(shape_cfg(turn_room=0.5))


def test_straight_on_it_needs_its_own_width():
    c = shape_cfg()
    assert corridor(c) == pytest.approx(0.44)
    assert in_the_way([(0.5, 0.50), (0.5, -0.50)], c) is None        # the sides of a 1 m door
    assert in_the_way([(0.67, 0.0)], c) is not None                  # straight ahead: as with the circle
    assert in_the_way([(0.5, 0.38)], c) is not None                  # a foot would hit it
    assert in_the_way([(0.1, 0.38)], c) is None                      # already beside the foot
    assert in_the_way([(0.85, 0.0)], c, brake=0.2) is not None       # the braking distance counts


def test_a_side_sensor_does_not_stop_it_for_the_side_of_a_door():
    s = {"side": dict(type="hcsr04", x=0.36, y=0.17, z=0.25, yaw_deg=75.0, pitch_deg=-10.0, fov_deg=30.0, stop_distance=0.0),
         "front": dict(type="hcsr04", x=0.49, y=0.0, z=0.23, yaw_deg=0.0, pitch_deg=-10.0, fov_deg=30.0, stop_distance=0.0)}
    circle = stop_distances(s, dict(shape_cfg(), body=None))
    real = stop_distances(s, shape_cfg())
    assert real["front"] == pytest.approx(circle["front"]) == pytest.approx(0.22)
    assert real["side"] == pytest.approx(0.24 / math.sin(math.radians(75)), abs=0.01) and real["side"] < circle["side"]
    s["side"]["stop_distance"] = 0.5
    assert stop_distances(s, shape_cfg())["side"] == 0.5             # its own still counts when larger


def test_it_goes_for_a_one_metre_door_and_not_for_a_narrow_one():
    c = shape_cfg()
    heading, free = choose_heading(door(1.0), 0.0, c)
    assert heading == 0.0 and free == 3.0
    assert choose_heading(door(0.8), 0.0, c)[1] < 3.0 or choose_heading(door(0.8), 0.0, c)[0] != 0.0


def test_in_the_doorway_it_goes_on_and_does_not_turn_on_the_spot():
    nav = Navigator(shape_cfg(), SENSORS)
    nav.start_forward(0.0)
    d = nav.step(0.0, (0.0, 0.0, 0.0), door(1.0, x=0.0), clear(), True)
    assert d.state == "forward" and d.v > 0, (d.state, d.why)
    assert nav.room is False                                         # the jambs are inside the room to turn


@pytest.mark.parametrize("side", [1, -1])
def test_the_body_does_not_swing_into_what_is_beside_it(side):
    c = shape_cfg()
    post = [(0.55, side * 0.30)]                                     # 5-10 cm beside the front of the body
    assert swing_free(post, 0.2, 0.0, c) == 0.0
    assert abs(swing_free(post, 0.2, side * 0.5, c)) < 0.5           # towards it: cut
    assert swing_free(post, 0.2, -side * 0.1, c) == pytest.approx(-side * 0.1)   # away from it: as asked


def test_with_the_way_shut_there_is_no_turn_that_will_do():
    assert swing_free([(0.70, 0.0)], 0.3, 0.0, shape_cfg()) is None
    assert swing_free([], 0.3, 0.4, shape_cfg()) == 0.4


def test_the_navigator_cuts_a_swing_whatever_decided_it():
    """Nav2 asks for a hard left with a post beside the front of the body."""
    nav = Navigator(shape_cfg(), SENSORS)
    pts = [(0.45, 0.42)]
    nav._step = lambda *a: (setattr(nav, "pts", pts), setattr(nav, "room", True), _decision(0.2, 0.5))[-1]
    d = nav.step(0.0, (0.0, 0.0, 0.0), pts, clear(), True)
    assert 0 <= d.w < 0.5


def _decision(v, w):
    from r2_nav.nav_core import Decision
    return Decision(v=v, w=w, state="nav2", why="test")


def test_a_turn_cut_short_is_cut_at_once():
    from r2_nav.shaping import shape
    c = shape_cfg()
    assert shape((0.2, 0.5), 0.2, 0.1, False, c, 0.1, no_turn=True)[1] == 0.1     # no ramp from 0.5
    assert shape((0.2, 0.0), 0.2, 0.5, False, c, 0.1, no_turn=True)[1] < 0.1      # turning more still ramps up


# ---------- what the lidar saw stays while it is beside R2, where nothing looks ----------

def _pass_by(cfg, wait=0.0):
    """Drives 0.8 m past a post 0.55 m to the left; the lidar (200 deg) sees it only while it is ahead."""
    nav = Navigator(cfg, SENSORS)
    nav.start_forward(0.0)
    half = math.radians(100)
    lidar = SENSORS["lidar"]
    t, x = 0.0, 0.0
    while x < 0.8:
        px, py = 0.8 - x, 0.55
        seen = abs(math.atan2(py - lidar["y"], px - lidar["x"])) <= half
        d = nav.step(t, (x, 0.0, 0.0), [(px, py)] if seen else [], clear(), True, speed=0.2)
        t, x = t + 0.1, x + 0.02
    for _ in range(int(wait / 0.1)):
        d = nav.step(t, (x, 0.0, 0.0), [], clear(), True)
        t += 0.1
    return nav, d


def test_with_the_body_it_remembers_what_the_lidar_saw_beside_it():
    nav, _ = _pass_by(shape_cfg())
    assert nav.room is False                                         # no turning on the spot: the post is still there
    assert np.hypot(nav.pts[:, 0], nav.pts[:, 1] - 0.55).min() < 0.1
    nav, _ = _pass_by(shape_cfg(), wait=35.0)
    assert nav.room is True                                          # not for ever: whoever it was has gone
    c = parse_nav("")
    assert _pass_by(c)[0].lidar_memory.any is False                  # without the body block, as before


def test_what_the_lidar_no_longer_sees_ahead_is_not_remembered():
    nav = Navigator(shape_cfg(), SENSORS)
    nav.start_forward(0.0)
    nav.step(0.0, (0.0, 0.0, 0.0), [(1.0, 0.1)], clear(), True)      # someone crosses in front...
    nav.step(0.1, (0.0, 0.0, 0.0), [], clear(), True)                # ...and is gone
    assert len(nav.pts) == 0


def test_a_low_box_can_be_remembered_for_half_a_minute():
    """6 s was not enough: R2 crawled past a low box, or waited for it to go, forgot it and drove into it."""
    c = parse_nav("memory_s: 30.0")
    assert c["memory_s"] == 30.0
    nav = Navigator(c, SENSORS)
    nav.start_forward(0.0)
    floor = next(n for n, s in SENSORS.items() if n == "tof_floor")
    nav.step(0.0, (0.0, 0.0, 0.0), [], clear(), True)
    nav.step(0.1, (0.0, 0.0, 0.0), [], {**clear(), floor: 0.2}, True)       # something low
    nav.step(20.0, (0.0, 0.0, 0.0), [], clear(), True)
    assert len(nav.pts) > 0
    nav.step(31.0, (0.0, 0.0, 0.0), [], clear(), True)
    assert len(nav.pts) == 0


def test_what_it_passes_well_clear_of_hardly_slows_it():
    # 2026-12-28: things 0.9 m off at 60 deg, nothing ahead: it crept at 0.075 of 0.25 m/s
    from r2_nav.nav_core import side_slow
    c = shape_cfg(safety_radius=0.66, turn_room=0.63 + 0.05)
    beside = [(0.45, 0.78), (0.45, -0.78)]
    assert side_slow(beside, 0.0, c) == pytest.approx(0.8)
    assert side_slow(beside, 0.0, dict(c, body=None)) < 0.65             # without the shape: as before
    assert side_slow([(0.5, 0.50)], 0.0, c) == pytest.approx(0.3)        # 6 cm from its side: slowly
    assert side_slow([(0.5, 0.78)], math.radians(50), c) < 0.8           # it turns towards it
    assert side_slow([(1.5, 0.0)], 0.0, c) == 1.0
