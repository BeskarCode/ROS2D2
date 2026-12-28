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
    assert max(nav.turn_free) < math.radians(80)                     # the jambs are where its front would sweep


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
    assert nav.turn_free[0] < math.pi                                # turning left its front would reach the post
    assert np.hypot(nav.pts[:, 0], nav.pts[:, 1] - 0.55).min() < 0.1
    nav, _ = _pass_by(shape_cfg(), wait=35.0)
    assert nav.turn_free == (math.pi, math.pi)                       # not for ever: whoever it was has gone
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
    assert side_slow([(0.5, 0.41)], 0.0, c) == pytest.approx(0.3)        # 5 cm from its side: slowly
    assert side_slow([(0.5, 0.78)], math.radians(50), c) < 0.8           # it turns towards it
    assert side_slow([(1.5, 0.0)], 0.0, c) == 1.0


def test_the_gap_it_leaves_beside_sets_the_speed():
    from r2_nav.nav_core import side_slow
    c = shape_cfg()
    f = [side_slow([(0.5, c["half_width"] + g)], 0.0, c) for g in (0.04, 0.10, 0.14, 0.20, 0.30)]
    assert f == sorted(f) and f[0] == pytest.approx(0.3) and f[-1] == pytest.approx(0.8)
    assert 0.5 < f[2] < 0.7                                # 14 cm: the usual at home (it crept at 0.3)


LIDAR_ONLY = {"lidar": dict(type="rplidar_c1", x=0.47, y=0.0, z=0.3, yaw_deg=0.0, pitch_deg=0.0, fov_deg=200.0, stop_distance=0.0)}


def forward_step(points, **over):
    c = shape_cfg(**over)
    nav = Navigator(c, LIDAR_ONLY)
    nav.start_forward(0.0)
    return nav, nav.step(0.0, (0.0, 0.0, 0.0), np.array(points, dtype=float), {}, True, speed=0.2)


def wall_ahead(x, half=1.0):
    return [(x, y) for y in np.arange(-half, half, 0.02)]


def test_it_turns_on_the_spot_while_there_is_still_room():
    # 2026-12-28 13:46: straight at what it had seen from 8 m; it stopped 10 cm from it and could not turn
    nav, d = forward_step(wall_ahead(1.1))
    assert d.state == "searching" and d.v == 0 and abs(d.w) > 0 and nav.room
    assert forward_step(wall_ahead(2.2))[1].state == "forward"            # far: it goes on, steering
    assert forward_step(wall_ahead(1.1), body=None)[1].state != "searching"


def test_it_does_not_turn_for_a_way_that_is_no_better():
    ring = [(1.12 * math.cos(a), 1.12 * math.sin(a)) for a in np.arange(-math.pi, math.pi, 0.02)]
    assert forward_step(ring)[1].state != "searching"


def test_the_turn_ends_facing_the_free_way():
    nav, _ = forward_step(wall_ahead(1.1))
    th, t, wall = 0.0, 0.0, np.array(wall_ahead(1.1))
    for _ in range(400):
        t += 0.1
        c, s = math.cos(-th), math.sin(-th)
        d = nav.step(t, (0.0, 0.0, th), np.c_[c * wall[:, 0] - s * wall[:, 1], s * wall[:, 0] + c * wall[:, 1]], {}, True, speed=d_v if t > 0.1 else 0.0)
        d_v = d.v
        th += d.w * 0.1
        if d.state == "forward":
            break
    assert d.state == "forward" and math.radians(30) < abs(th) < math.radians(120)


# ---------- turning on the spot with its real shape (2026-12-28: a chair leg beside it, and it stayed "boxed in") ----------

def test_what_is_beside_it_does_not_keep_it_from_turning_away():
    from r2_nav.nav_core import turn_free
    c = shape_cfg()
    left, right = turn_free([(0.10, 0.56)], c)                           # 18 cm from its left foot
    assert left < math.radians(80) and right > math.radians(90)
    assert turn_free([(0.10, -0.56)], c) == (right, left)
    assert turn_free([(2.0, 0.0)], c) == turn_free([], c) == (math.pi, math.pi)


def test_the_turn_never_brings_its_shape_nearer_than_the_margin():
    from r2_nav.nav_core import TURN_KEEP, body_distance, turn_free
    c = shape_cfg()
    for deg in range(0, 360, 15):
        for r in (0.45, 0.50, 0.55, 0.60, 0.66):
            x, y = r * math.cos(math.radians(deg)), r * math.sin(math.radians(deg))
            start = float(body_distance(np.array([x]), np.array([y]), c)[0])
            if start <= 0:
                continue
            for side, free in zip((1, -1), turn_free([(x, y)], c)):
                for a in np.arange(0, free + 1e-6, math.radians(1)):
                    px, py = x * math.cos(a) + side * y * math.sin(a), -side * x * math.sin(a) + y * math.cos(a)
                    d = float(body_distance(np.array([px]), np.array([py]), c)[0])
                    assert d > min(TURN_KEEP, start) - 0.03, (deg, r, side, math.degrees(a), d)


def test_boxed_in_it_turns_the_way_its_shape_fits():
    leg = [(0.05, 0.52 + 0.01 * i) for i in range(4)]                    # beside its left foot
    nav, d = forward_step(wall_ahead(0.95, 0.6) + leg)
    t = 0.0
    while d.state == "waiting" and t < 5:                                # it waits a moment first
        t += 0.1
        d = nav.step(t, (0.0, 0.0, 0.0), np.array(wall_ahead(0.95, 0.6) + leg), {}, True)
    assert d.state == "searching" and d.w < 0


def test_with_things_all_round_it_stays_still():
    ring = [(0.60 * math.cos(a), 0.60 * math.sin(a)) for a in np.arange(-math.pi, math.pi, 0.05)]
    nav = Navigator(shape_cfg(), LIDAR_ONLY)
    nav.start_forward(0.0)
    for i in range(80):
        d = nav.step(i * 0.1, (0.0, 0.0, 0.0), np.array(ring), {}, True)
        assert d.v == 0 and d.w == 0
    assert d.state == "stuck"


def test_a_turn_on_the_spot_is_cut_when_something_comes_where_it_would_sweep():
    c = shape_cfg()
    nav = Navigator(c, LIDAR_ONLY)
    post = [(0.55, 0.25)]                                            # just left of its front
    for w, cut in ((0.5, True), (-0.5, False)):
        nav._step = lambda *a: (nav._sense(0.0, np.array(post), {}, {}, _decision(0, 0)), _decision(0.0, w))[-1]
        d = nav.step(0.0, (0.0, 0.0, 0.0), np.array(post), {}, True)
        assert (d.w == 0) is cut and d.no_turn
