# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import copy
import json
import math
import os
import re

import pytest

from r2_nav import nav_core
from r2_nav.nav_core import (NavConfigError, Navigator, RangeFilter, choose_heading, clearance,
                             brake_speed, corridor, parse_nav, state_json, stop_distances)
from r2_sensors.config import load_sensors

SENSORS = load_sensors(os.path.join(os.path.dirname(__file__), "..", "..", "r2_sensors", "test", "sensors_tests.yaml"))
FRONT = ["tof_front_left", "tof_front", "tof_front_right", "sonar_front_left", "sonar_front_right"]


# no wait nor backing up before the search turn (recovery ladder, item 4; sudden wait, item 5): the tests of the search itself
NO_LADDER = {"recover_wait_s": 0.0, "allow_reverse": False, "sudden_wait_s": 0.0}


def cfg(**over):
    c = parse_nav("")
    c.update(over)
    return c


FLOOR = 0.28 / math.sin(math.radians(40))      # what the floor ToF reads on a flat floor


def clear_ranges(**over):
    r = {n: None for n in SENSORS if n != "lidar"}
    r["tof_floor"] = FLOOR
    r.update(over)
    return r


def run(nav, steps, pose=(0.0, 0.0, 0.0), scan=None, ranges=None, auto=True, t0=0.0, dt=0.1):
    out = []
    for i in range(steps):
        out.append(nav.step(t0 + i * dt, pose, [] if scan is None else scan, clear_ranges() if ranges is None else ranges, auto))
    return out


# ---------- nav.yaml ----------

def test_defaults():
    c = parse_nav("")
    assert c["max_turn_deg"] == 15 and c["safety_radius"] == 0.55 and c["sounds"]["give_up"] == "S1:$41"
    # a 40 kg droid: gentle ramps, and power caps like ShadowMD's drivespeed / turnspeed
    assert c["accel"] == 0.25 and c["turn_accel_deg"] == 20
    assert c["max_drive_power"] == 40 and c["max_turn_power"] == 30


def test_power_caps_speed_and_turn():
    nav = Navigator(cfg(max_drive_power=10, max_turn_power=6), SENSORS)
    nav.set_goal(2.0, 0.0)
    d = run(nav, 3)[-1]
    assert 0 < d.v <= 10 / 50 + 1e-9                                 # 10 units at 50 units per m/s
    nav.set_goal(0.0, 2.0)                                          # 90 degrees to the left: a big turn
    d = run(nav, 1)[-1]
    assert 0 < d.w <= 6 / 30 + 1e-9


def test_braking_distance_counts():
    # at 0.3 m/s with 0.25 m/s² it needs 0.18 m to stop: 0.45 m ahead is already too close
    nav = Navigator(cfg(), SENSORS)
    nav.set_goal(2.0, 0.0)
    d = nav.step(0.0, (0, 0, 0), [], clear_ranges(tof_front=0.45), True, speed=0.3)
    assert d.state == "stop" and d.stops["tof_front"] == pytest.approx(0.32 + 0.18, abs=0.01)   # a ToF: no reaction term
    d2 = Navigator(cfg(), SENSORS)
    d2.set_goal(2.0, 0.0)
    assert d2.step(0.0, (0, 0, 0), [], clear_ranges(tof_front=0.45), True, speed=0.0).state != "stop"


@pytest.mark.parametrize("text,needle", [
    ("safety_radius: 0\n", "safety_radius"),
    ("max_speed: -1\n", "max_speed"),
    ("give_up_after: 0\n", "give_up_after"),
    ("on_blocked: fly\n", "on_blocked"),
    ("sounds: {blocked: 'rm -rf'}\n", "sounds.blocked"),
    ("a: [1\n", "YAML"),
])
def test_bad_nav_yaml(text, needle):
    with pytest.raises(NavConfigError, match=re.escape(needle)):
        parse_nav(text)


# ---------- stop distances from the safety circle ----------

def test_stop_from_circle():
    s = stop_distances(SENSORS, cfg())
    assert s["tof_front"] == pytest.approx(0.32, abs=0.005)
    assert s["sonar_front_left"] == pytest.approx(0.35)            # its own, larger
    assert s["lidar"] == 0


def test_stop_distance_of_a_floor_sensor_is_its_low_limit():
    # shorter than the floor by 3 cm of height (at 40 deg: 4.7 cm of reading) = something low
    s = stop_distances(SENSORS, cfg())
    assert s["tof_floor"] == pytest.approx(FLOOR - 0.03 / math.sin(math.radians(40)))


def test_a_calibrated_floor_sensor_stops_at_its_own_floor():
    sensors = {**SENSORS, "tof_floor": {**SENSORS["tof_floor"], "floor_normal": 0.50,
                                         "floor_at": {"z": SENSORS["tof_floor"]["z"], "pitch_deg": 40.0}}}
    assert stop_distances(sensors, cfg())["tof_floor"] == pytest.approx(0.50 - 0.03 / math.sin(math.radians(40)))


def test_own_stop_below_circle_changes_nothing():
    sensors = copy.deepcopy(SENSORS)
    sensors["tof_front"]["stop_distance"] = 0.05
    assert stop_distances(sensors, cfg())["tof_front"] == pytest.approx(0.32, abs=0.005)


@pytest.mark.parametrize("old", ["true", "false"])
def test_old_switch_is_dropped(old):
    c = parse_nav(f"sensors_may_stop_earlier: {old}\n")
    assert "sensors_may_stop_earlier" not in c
    assert stop_distances(SENSORS, c)["sonar_front_left"] == pytest.approx(0.35)


# ---------- filter ----------

def test_filter_ignores_one_ghost():
    f = RangeFilter()
    for v in [1.0, 1.0, 0.2, 1.0, 1.0]:
        out = f.update(v)
    assert out == pytest.approx(1.0, abs=0.05)


def test_filter_needs_three():
    f = RangeFilter()
    outs = [f.update(v) for v in [None, None, 1.0]]
    assert outs[-1] is None


# ---------- heading ----------

def test_clearance_and_heading():
    pts = [(1.0, 0.0)]                                              # something 1 m ahead
    assert clearance(pts, 0.0) == pytest.approx(1.0)
    assert clearance(pts, math.radians(90)) == 3.0
    h, c = choose_heading([(0.6, 0.0), (0.6, 0.1), (0.6, -0.1)], 0.0, cfg())
    assert abs(h) >= math.radians(20) and c > 0.6



def _corner_points(x, y, th, x_wall=3.0, y_wall=2.0, fov_deg=110):
    """What a lidar at (x, y, th) sees of a room corner: walls at x = x_wall and y = y_wall."""
    pts = []
    for k in range(-300, 301):
        t = k / 100
        for wx, wy in ((x_wall, t), (t, y_wall)):
            dx, dy = wx - x, wy - y
            bx, by = dx * math.cos(th) + dy * math.sin(th), -dx * math.sin(th) + dy * math.cos(th)
            if abs(math.atan2(by, bx)) <= math.radians(fov_deg):
                pts.append((bx, by))
    return pts


def test_a_goal_near_the_walls_is_not_avoided_for_the_walls_behind_it():
    # the nav bench's "goal across the room" (2.2, 1.2), 0.8 m from two walls: from 0.26 m off it, facing
    # away, the way to the goal is free for 0.99 m, past the goal and its safety circle. The walls beyond
    # the goal used to make it pick a heading away from it (+50 deg for a goal at -84 deg), so it went
    # round and round the goal and gave up
    x, y, th = 1.97, 1.08, math.radians(112)
    want = wrap(math.atan2(1.2 - y, 2.2 - x) - th)
    gd = math.hypot(2.2 - x, 1.2 - y)
    pts = _corner_points(x, y, th)
    h, c = choose_heading(pts, want, cfg(), goal_dist=gd)
    assert abs(wrap(h - want)) <= math.radians(10)
    assert c > gd + cfg()["safety_radius"]
    # far from any goal (or with none: Go forward, follow) the walls still count from slow_from on
    h_far, _ = choose_heading(pts, want, cfg())
    assert h_far > 0

# ---------- the navigator ----------

def test_goes_straight_when_clear():
    nav = Navigator(cfg(), SENSORS)
    nav.set_goal(2.0, 0.0)
    d = run(nav, 3)[-1]
    assert d.state == "going" and d.v > 0 and abs(d.w) < 0.05


def test_manual_without_auto_mode():
    nav = Navigator(cfg(), SENSORS)
    nav.set_goal(2.0, 0.0)
    d = run(nav, 3, auto=False)[-1]
    assert (d.v, d.w, d.state) == (0, 0, "manual")


def test_no_data_no_motion():
    nav = Navigator(cfg(), SENSORS)
    nav.set_goal(2.0, 0.0)
    d = nav.step(0.0, (0, 0, 0), None, {}, True)
    assert d.v == 0 and d.state == "no data"


def test_stops_before_circle():
    nav = Navigator(cfg(), SENSORS)
    nav.set_goal(2.0, 0.0)
    d = run(nav, 1, ranges=clear_ranges(tof_front=0.30))[-1]
    assert d.state == "stop" and d.v == 0 and "blocked" in d.events


def test_turns_one_way():
    nav = Navigator(cfg(), SENSORS)
    nav.set_goal(2.0, 0.0)
    ds = run(nav, 10, ranges=clear_ranges(tof_front=0.2))
    signs = {math.copysign(1, d.w) for d in ds}
    assert len(signs) == 1 and all(d.v == 0 for d in ds)


def test_reverse_only_if_allowed():
    nav = Navigator(cfg(on_blocked="reverse", allow_reverse=False), SENSORS)
    nav.set_goal(2.0, 0.0)
    assert all(d.v >= 0 for d in run(nav, 20, ranges=clear_ranges(tof_front=0.2)))


def test_reverse_backs_up_then_turns():
    nav = Navigator(cfg(on_blocked="reverse"), SENSORS)
    nav.set_goal(2.0, 0.0)
    ds = run(nav, 40, ranges=clear_ranges(tof_front=0.2))
    assert ds[0].state == "reversing" and ds[0].v < 0
    assert sum(1 for d in ds if d.state == "reversing") <= 21          # 0.30 m at 0.15 m/s
    assert ds[-1].state in ("stop", "turning")


def test_reverse_watches_rear():
    nav = Navigator(cfg(on_blocked="reverse"), SENSORS)
    nav.set_goal(2.0, 0.0)
    d = run(nav, 1, ranges=clear_ranges(tof_front=0.2, sonar_rear=0.1))[-1]
    assert d.v >= 0 and d.state in ("stop", "turning")


def test_waits_then_turns():
    nav = Navigator(cfg(on_blocked="wait"), SENSORS)
    nav.set_goal(2.0, 0.0)
    ds = run(nav, 50, ranges=clear_ranges(tof_front=0.2))
    assert ds[0].state == "waiting" and ds[0].v == 0 and ds[0].w == 0
    assert ds[-1].state in ("stop", "turning")


def test_gives_up_and_stays():
    nav = Navigator(cfg(give_up_after=2), SENSORS)
    nav.set_goal(2.0, 0.0)
    t = 0.0
    events = []
    for _ in range(3):                                              # three times blocked, freed in between
        for d in run(nav, 3, ranges=clear_ranges(tof_front=0.2), t0=t):
            events += d.events
        t += 0.3
        for d in run(nav, 15, t0=t):
            events += d.events
        t += 1.5
    last = run(nav, 100, t0=t)
    assert "give_up" in events and all(d.v == 0 and d.state == "gave up" for d in last)
    nav.set_goal(2.0, 0.0)
    assert run(nav, 2, t0=t + 20)[-1].state == "going"


def test_blocks_while_making_progress_do_not_give_up():
    # skirting a table: briefly blocked again and again, but getting closer each time
    nav = Navigator(cfg(give_up_after=2), SENSORS)
    nav.set_goal(4.0, 0.0)
    t, x = 0.0, 0.0
    states = []
    for _ in range(5):
        states += [d.state for d in run(nav, 2, pose=(x, 0, 0), ranges=clear_ranges(tof_front=0.2), t0=t)]
        t += 0.2
        states += [d.state for d in run(nav, 10, pose=(x, 0, 0), t0=t)]
        t += 1.0
        x += 0.6                                                    # 0.6 m closer before the next block
    assert "gave up" not in states


def test_watchdog_counts_a_try():
    nav = Navigator(cfg(), SENSORS)
    nav.set_goal(2.0, 0.0)
    run(nav, 130)                                                   # 13 s without getting closer
    assert nav.tries == 1


def test_arrived_event():
    nav = Navigator(cfg(), SENSORS)
    nav.set_goal(2.0, 0.0)
    d = run(nav, 1, pose=(1.8, 0.0, 0.0))[-1]
    assert d.state == "arrived" and "arrived" in d.events and d.v == 0


def test_obstacle_event_throttled():
    nav = Navigator(cfg(), SENSORS)
    nav.set_goal(2.0, 0.0)
    ds = run(nav, 20, ranges=clear_ranges(tof_front=0.6))
    assert sum(d.events.count("obstacle") for d in ds) == 1


def test_auto_on_event():
    nav = Navigator(cfg(), SENSORS)
    run(nav, 2, auto=False)
    assert "auto_on" in run(nav, 1, auto=True)[-1].events


# ---------- the floor sensor ----------

def test_floor_sensor_stops_for_something_low():
    # a box under the lidar's plane cuts the floor beam short
    nav = Navigator(cfg(), SENSORS)
    nav.set_goal(2.0, 0.0)
    d = run(nav, 1, ranges=clear_ranges(tof_floor=0.30))[-1]
    assert d.state == "stop" and d.v == 0 and "tof_floor" in d.why


@pytest.mark.parametrize("reading", [None, FLOOR * 1.6])
def test_floor_sensor_stops_at_a_drop(reading):
    # no floor where there should be one: a step down or a hole
    nav = Navigator(cfg(), SENSORS)
    nav.set_goal(2.0, 0.0)
    run(nav, 1)                                                          # it has seen the floor
    d = run(nav, 1, ranges=clear_ranges(tof_floor=reading), t0=0.1)[-1]
    assert d.state == "stop" and d.v == 0 and "floor" in d.why


def test_floor_sensor_on_a_flat_floor_lets_it_go():
    nav = Navigator(cfg(), SENSORS)
    nav.set_goal(2.0, 0.0)
    assert run(nav, 3, ranges=clear_ranges(tof_floor=FLOOR * 1.05))[-1].v > 0
    nav2 = Navigator(cfg(), SENSORS)
    nav2.set_goal(2.0, 0.0)
    r = clear_ranges()
    del r["tof_floor"]                                       # not reporting: it does not stop R2
    assert run(nav2, 3, ranges=r)[-1].v > 0


def test_drifting_away_from_the_goal_counts_a_try():
    # steering round things must not become a walk away from the goal: 0.5 m further than the
    # closest it got counts as a failed try (and enough of them make it give up)
    nav = Navigator(cfg(give_up_after=1), SENSORS)
    nav.set_goal(1.0, 0.0)
    nav.step(0.0, (0.6, 0.0, 0.0), [], clear_ranges(), True)            # 0.4 m to go
    d = nav.step(0.1, (0.2, 0.0, 0.0), [], clear_ranges(), True)        # 0.8 m: not yet
    assert d.tries == 0
    d = nav.step(0.2, (0.0, 0.0, 0.0), [], clear_ranges(), True)        # 1.0 m: 0.6 further
    assert d.tries == 1 and "blocked" in d.events
    nav.step(0.3, (0.0, 0.0, 0.0), [], clear_ranges(), True)
    d = nav.step(0.4, (-0.6, 0.0, 0.0), [], clear_ranges(), True)       # again: second try > 1
    assert d.state == "gave up"


def test_slows_down_near_things_even_beside_its_path():
    # something 0.7 m away at 45 deg is not in the way, but R2 goes slower past it
    nav = Navigator(cfg(), SENSORS)
    nav.set_goal(3.0, 0.0)
    free = run(nav, 3)[-1].v
    nav2 = Navigator(cfg(), SENSORS)
    nav2.set_goal(3.0, 0.0)
    near = run(nav2, 3, scan=[(0.5, 0.5)])[-1].v
    assert free == pytest.approx(cfg()["max_speed"]) and 0 < near <= 0.5 * free


def test_floor_sensor_without_a_first_reading_does_not_stop():
    # the filter needs 3 readings: 'nothing yet' at start-up is not 'no floor'
    nav = Navigator(cfg(), SENSORS)
    nav.set_goal(2.0, 0.0)
    d = run(nav, 2, ranges=clear_ranges(tof_floor=None))[-1]
    assert d.state != "stop" and d.tries == 0
    run(nav, 1, ranges=clear_ranges())                                   # it has seen the floor
    assert run(nav, 1, ranges=clear_ranges(tof_floor=None), t0=1.0)[-1].state == "stop"


def test_coming_back_to_where_it_was_does_not_start_the_count_again():
    # wander off (a try, 1.6 m to go), come back to 1.1 m and get blocked there: 0.5 m closer
    # than the last try, but not closer than it ever was (1.0 m), so the count goes on
    nav = Navigator(cfg(give_up_after=1), SENSORS)
    nav.set_goal(2.0, 0.0)
    nav.step(0.0, (1.0, 0.0, 0.0), [], clear_ranges(), True)
    assert nav.step(0.1, (0.4, 0.0, 0.0), [], clear_ranges(), True).tries == 1
    d = nav.step(0.2, (0.9, 0.0, 0.0), [], clear_ranges(tof_front=0.1), True)
    assert d.state == "gave up"


# ---------- ignored sensors (enabled: false) ----------
from r2_nav.nav_core import state_json  # noqa: E402
from r2_sensors.config import in_use  # noqa: E402


def test_reconfigure_with_no_sensors_in_use():
    nav = Navigator(cfg(), SENSORS)
    nav.reconfigure(sensors={})
    assert nav.sensors == {}


def test_ignored_front_sensor_does_not_stop():
    nav = Navigator(cfg(), SENSORS)
    nav.set_goal(2.0, 0.0)
    d = run(nav, 1, ranges=clear_ranges(tof_front=0.10))[-1]
    assert d.state == "stop" and "tof_front" in d.why
    ignored = {n: ({**s, "enabled": False} if n == "tof_front" else s) for n, s in SENSORS.items()}
    nav2 = Navigator(cfg(), in_use(ignored))
    nav2.set_goal(2.0, 0.0)
    d2 = run(nav2, 1, ranges=clear_ranges(tof_front=0.10))[-1]
    assert "tof_front" not in (d2.why or "")


def test_ignored_lidar_counts_as_no_lidar():
    from r2_nav.lidar_gate import motor_policy
    s = {n: ({**v, "enabled": False, "motor": "with_modes"} if n == "lidar" else v) for n, v in SENSORS.items()}
    assert motor_policy(in_use(s)) == "always"


def test_state_json_lists_ignored():
    nav = Navigator(cfg(), SENSORS)
    d = run(nav, 1)[-1]
    import json
    assert json.loads(state_json(d, None, None, {}, {}, ignored=["tof_front"]))["ignored"] == ["tof_front"]


# ---------- Go forward ----------
from r2_nav.nav_core import wrap  # noqa: E402


def wm_of(c):
    return min(math.radians(c["max_turn_deg"]), c["max_turn_power"] / 30)


def wall_ahead(at=0.45, half=0.6):
    return [(at, y / 20) for y in range(int(-half * 20), int(half * 20) + 1)]


def test_forward_drives_straight_in_open_room():
    nav = Navigator(cfg(), SENSORS)
    nav.start_forward(0.0)
    d = run(nav, 20)[-1]
    assert d.state == "forward" and d.v > 0.1 and abs(d.w) < 0.01


def test_forward_keeps_its_heading_after_steering():
    nav = Navigator(cfg(), SENSORS)
    nav.start_forward(0.0)
    d = run(nav, 5, pose=(0.0, 0.0, 0.3))[-1]          # pushed 17 deg left: steers back right
    assert d.state == "forward" and d.w < 0


def test_forward_turns_slowly_when_blocked_and_leaves_by_the_gap():
    c = cfg(**NO_LADDER)
    nav = Navigator(c, SENSORS)
    nav.start_forward(0.0)
    left_free = wall_ahead() + [(0.2 + k / 10, -0.5) for k in range(10)]   # something on the right too
    d = run(nav, 3, scan=left_free)[-1]
    assert d.state == "searching" and d.v == 0
    assert 0 < d.w <= c["search_turn"] * wm_of(c) + 1e-9   # slowly, towards the free side
    d = run(nav, 3, pose=(0.0, 0.0, 1.2), t0=1.0)[-1]   # turned 69 deg: nothing ahead now
    assert d.state == "forward" and d.v > 0
    assert nav.forward_th == pytest.approx(1.2)


def test_forward_gives_up_after_a_full_turn():
    c = cfg()
    nav = Navigator(c, SENSORS)
    nav.start_forward(0.0)
    boxed = [(0.45 * math.cos(math.radians(a)), 0.45 * math.sin(math.radians(a))) for a in range(0, 360, 5)]
    th, t, events, turned = 0.0, 0.0, [], 0.0
    for _ in range(3000):
        d = nav.step(t, (0.0, 0.0, th), boxed, clear_ranges(), True)
        events += d.events
        if d.state == "gave up":
            break
        assert d.v <= 0                                  # never into the box
        th = wrap(th + d.w * 0.1)
        turned += abs(d.w * 0.1)
        t += 0.1
    assert d.state == "gave up" and "give_up" in events
    assert turned >= 2 * math.pi - 0.1
    assert d.v == 0 and d.w == 0 and nav.forward_th is None


def test_forward_with_no_data_does_not_move():
    nav = Navigator(cfg(), SENSORS)
    nav.start_forward(0.0)
    d = nav.step(0.0, (0.0, 0.0, 0.0), None, {}, True)
    assert d.state == "no data" and d.v == 0 and d.w == 0


def test_cancel_stops_forward():
    nav = Navigator(cfg(), SENSORS)
    nav.start_forward(0.0)
    nav.cancel()
    assert nav.forward_th is None and run(nav, 2)[-1].state == "idle"


# ---------- nothing inside the safety circle ahead (goto, patrol, forward) ----------
BESIDE_LEFT = [(0.3, 0.4)]            # 0.50 m away (< 0.55), 53 deg left: outside the 0.72 m wide path


def test_goto_does_not_drive_on_with_something_inside_the_circle_ahead():
    nav = Navigator(cfg(), SENSORS)
    nav.set_goal(3.0, 0.0)
    d = run(nav, 3, scan=BESIDE_LEFT)[-1]
    assert d.v <= 0 and d.w < 0                      # turns away from it (right), no closer
    assert "safety circle" in d.why


def test_something_inside_the_circle_behind_does_not_stop_it():
    nav = Navigator(cfg(), SENSORS)
    nav.set_goal(3.0, 0.0)
    d = run(nav, 10, scan=[(-0.25, 0.45)])[-1]
    assert d.v > 0                                   # moving away from it
    nav2 = Navigator(cfg(), SENSORS)
    nav2.set_goal(3.0, 0.0)
    d = run(nav2, 10, scan=[(0.1, 0.54)])[-1]        # a wall alongside, 80 deg: not ahead
    assert d.v > 0 and "safety circle" not in d.why


def test_forward_searches_with_something_inside_the_circle_ahead():
    nav = Navigator(cfg(**NO_LADDER), SENSORS)
    nav.start_forward(0.0)
    d = run(nav, 3, scan=BESIDE_LEFT)[-1]
    assert d.state == "searching" and d.v == 0 and d.w < 0


# ---------- the Go forward / safety circle settings live in nav.yaml ----------
def test_new_settings_have_defaults_and_ranges():
    c = parse_nav("")
    assert (c["safety_cone_deg"], c["search_turn"], c["search_free"], c["search_wide_deg"],
            c["search_near"], c["forward_stuck_s"]) == (90, 0.5, 0.3, 60, 0.1, 8)
    assert parse_nav("search_turn: 0.8\n")["search_turn"] == 0.8
    with pytest.raises(NavConfigError, match="safety_cone_deg"):
        parse_nav("safety_cone_deg: 120\n")


def test_search_turn_comes_from_the_settings():
    c = cfg(search_turn=1.0, **NO_LADDER)
    nav = Navigator(c, SENSORS)
    nav.start_forward(0.0)
    d = run(nav, 3, scan=wall_ahead() + [(0.2 + k / 10, -0.5) for k in range(10)])[-1]
    assert d.state == "searching" and d.w == pytest.approx(wm_of(c))


# ---------- Patrol and Free roam: the wander block of nav.yaml ----------
def test_wander_defaults():
    w = parse_nav("")["wander"]
    assert w == {"max_speed": 0.15, "radius": 2.0, "turn_every_s": [8, 20], "turn_deg": [30, 120],
                 "pause_chance": 0.3, "pause_s": [3, 8], "greet_size": 0.08, "greet_s": 10, "greet_cooldown_s": 20,
                 "blocked_s": 3, "heading_home_deg": 30, "hello": "S1:$12", "idle_sounds": []}


def test_wander_partial_block_keeps_the_rest():
    w = parse_nav("wander: {radius: 3.5, idle_sounds: ['S1:$15', 'S1:$16']}\n")["wander"]
    assert w["radius"] == 3.5 and w["idle_sounds"] == ["S1:$15", "S1:$16"] and w["max_speed"] == 0.15


@pytest.mark.parametrize("text,key", [
    ("wander: {radius: 50}", "wander.radius"),
    ("wander: {max_speed: 0.9}", "wander.max_speed"),
    ("wander: {turn_every_s: [20, 8]}", "wander.turn_every_s"),
    ("wander: {pause_s: [3]}", "wander.pause_s"),
    ("wander: {turn_deg: [30, 500]}", "wander.turn_deg"),
    ("wander: {pause_chance: true}", "wander.pause_chance"),
    ("wander: {hello: nope}", "wander.hello"),
    ("wander: {idle_sounds: ['S1:$15', 'nope']}", "wander.idle_sounds"),
    ("wander: {speed: 1}", "wander.speed"),
    ("wander: 3", "wander"),
])
def test_wander_bad_values_name_the_key(text, key):
    with pytest.raises(NavConfigError, match=re.escape(key)):
        parse_nav(text + "\n")


def test_wander_param_checks_one_live_value():
    from r2_nav.nav_core import wander_param_error
    assert wander_param_error("radius", 3.0) is None
    assert wander_param_error("turn_every_s", [5.0, 9.0]) is None
    assert "wander.radius" in wander_param_error("radius", 99.0)
    assert "wander.turn_every_s" in wander_param_error("turn_every_s", [9.0, 5.0])
    assert "wander.idle_sounds" in wander_param_error("idle_sounds", ["x"])
    assert "unknown" in wander_param_error("speed", 1.0)


# ---------- Patrol and Free roam: the navigator follows the course the wander node gives ----------
def test_steer_follows_the_given_heading():
    nav = Navigator(cfg(), SENSORS)
    nav.steer(0.5, False)                                # 29 deg left of where R2 points
    d = run(nav, 3)[-1]
    assert d.state == "forward" and d.w > 0
    nav.steer(-0.5, False)
    d = run(nav, 3, t0=1.0)[-1]
    assert d.w < 0


def test_hold_stops_feet():
    nav = Navigator(cfg(), SENSORS)
    nav.steer(0.0, True)
    d = run(nav, 3)[-1]
    assert d.state == "holding" and d.v == 0 and d.w == 0 and d.why == "looking around"
    nav.steer(0.0, False)
    assert run(nav, 3, t0=1.0)[-1].v > 0


def test_wander_speed_cap():
    nav = Navigator(cfg(max_speed=0.35), SENSORS)
    nav.wandering = True
    nav.steer(0.0, False)
    d = run(nav, 20)[-1]
    assert 0 < d.v <= 0.15 + 1e-9
    nav.wandering = False
    assert run(nav, 20, t0=3.0)[-1].v > 0.15


def test_steer_does_not_interrupt_search():
    c = cfg(**NO_LADDER)
    nav = Navigator(c, SENSORS)
    nav.steer(0.0, False)
    left_free = wall_ahead() + [(0.2 + k / 10, -0.5) for k in range(10)]
    d = run(nav, 3, scan=left_free)[-1]
    assert d.state == "searching" and d.w > 0
    nav.steer(-1.0, False)                               # a course to the right while it looks left for a way out
    d = run(nav, 2, scan=left_free, t0=1.0)[-1]
    assert d.state == "searching" and d.w > 0


def test_steer_after_gave_up_restarts():
    nav = Navigator(cfg(), SENSORS)
    nav.steer(0.0, False)
    nav.gave_up, nav.forward_th = "no way out after a full turn: stopped", None   # where a full turn leaves it
    nav.steer(1.0, False)
    d = run(nav, 3)[-1]
    assert d.state == "forward" and nav.forward_th == pytest.approx(1.0) and nav.gave_up is None


def test_go_forward_after_a_wander_hold_moves():
    nav = Navigator(cfg(), SENSORS)
    nav.steer(0.0, True)                                 # Patrol, looking round
    run(nav, 2)
    nav.cancel()
    nav.start_forward(0.0)                               # then Go forward
    assert run(nav, 5, t0=1.0)[-1].v > 0


def test_wander_turns_on_the_spot_to_a_course_behind():
    c = cfg()
    nav = Navigator(c, SENSORS)
    nav.wandering = True
    nav.steer(2.5, False)                                # 143 deg left, nothing in the way
    d = run(nav, 3)[-1]
    assert d.state == "turning" and d.v == 0 and 0 < d.w <= c["search_turn"] * wm_of(c) + 1e-9


def test_wander_keeps_the_way_out_for_a_while():
    nav = Navigator(cfg(**NO_LADDER), SENSORS)
    nav.wandering = True
    nav.steer(0.0, False)
    left_free = wall_ahead() + [(0.2 + k / 10, -0.5) for k in range(10)]
    run(nav, 3, scan=left_free)                           # boxed in: searching
    run(nav, 2, pose=(0.0, 0.0, 1.2), t0=1.0)             # out, along 1.2 rad
    assert not nav.searching and nav.forward_th == pytest.approx(1.2)
    nav.steer(0.0, False)                                 # the head asks for the blocked way again
    assert nav.forward_th == pytest.approx(1.2)           # not yet: it keeps the way out
    run(nav, 1, pose=(0.0, 0.0, 1.2), t0=6.5)
    nav.steer(0.0, False)
    assert nav.forward_th == pytest.approx(0.0)           # 5 s later the head's course counts again


# ---------- item 3: progress seen by the lidar when the odometry only has the commands ----------
def test_scan_progress_flags_a_push_without_progress():
    from r2_nav.nav_core import ScanProgress
    p = ScanProgress(); assert not any(p.update(t / 10, 0.1, 1.5) for t in range(20)); assert p.update(3.1, 0.1, 1.5)


def test_scan_progress_ok_when_the_wall_gets_closer():
    from r2_nav.nav_core import ScanProgress
    p = ScanProgress(); assert not any(p.update(t / 10, 0.1, 2.0 - 0.01 * t) for t in range(40))


def test_scan_progress_ignores_open_space():
    from r2_nav.nav_core import ScanProgress
    p = ScanProgress(); assert not any(p.update(t / 10, 0.1, 3.0) for t in range(40))


# ---------- item 4: recovery ladder and give-ups in Go forward / wander ----------
def test_forward_without_room_to_turn_does_not_turn():
    nav = Navigator(cfg(), SENSORS); nav.start_forward(0.0)
    d = run(nav, 50, scan=[(0.25, 0.25), (0.45, 0.0)])[-1]     # wait 1.5 s + reverse 2 s (fixed pose), then stuck
    assert d.w == 0.0 and d.hard_stop and d.state == "stuck"


def test_wander_stops_for_good_after_three_give_ups():
    nav = Navigator(cfg(), SENSORS); nav.wandering = True
    nav.wander_give_ups = 3
    nav.steer(0.0, False); assert nav.forward_th is None
    nav.on_mode_change(); nav.steer(0.0, False); assert nav.forward_th == 0.0


def test_the_ladder_does_not_reverse_with_allow_reverse_off():
    nav = Navigator(cfg(allow_reverse=False), SENSORS); nav.start_forward(0.0)
    assert all(d.v >= 0 for d in run(nav, 50, scan=[(0.25, 0.25), (0.45, 0.0)]))



def test_turning_to_a_new_course_ends_the_ladder():
    # Patrol at the end of a dead end: a new course behind cancels the wait/back-up; turning to it and
    # the ladder must not take turns tick by tick (the feet would chatter)
    nav = Navigator(cfg(), SENSORS); nav.wandering = True
    nav.steer(0.0, False)
    wall = [(0.62, y / 10) for y in range(-5, 6)]          # beyond the circle, closer than search_near
    assert nav.step(0.0, (0, 0, 0), wall, clear_ranges(), True).state == "waiting"
    nav.steer(2.5, False)
    assert nav.step(0.1, (0, 0, 0), wall, clear_ranges(), True).state == "turning"
    nav.steer(0.3, False)
    d = nav.step(0.2, (0, 0, 0), wall, clear_ranges(), True)
    assert d.state not in ("waiting", "reversing"), d.why

# ---------- item 1: reaction time in the front sensors' stop distance; no lag on approach ----------
def test_reaction_auto_from_the_sonar_count():
    from r2_nav.nav_core import reaction_time
    assert reaction_time(SENSORS) == pytest.approx(0.6)
    assert reaction_time({n: s for n, s in SENSORS.items() if s["type"] != "hcsr04"}) == 0.0


def test_stop_distance_grows_with_reaction_s():
    base = Navigator(cfg(reaction_s=0.0), SENSORS); slow = Navigator(cfg(reaction_s=0.6), SENSORS)
    for nav in (base, slow): nav.set_goal(3.0, 0.0)
    a = base.step(0.0, (0, 0, 0), [], clear_ranges(), True, speed=0.3).stops["sonar_front_left"]
    b = slow.step(0.0, (0, 0, 0), [], clear_ranges(), True, speed=0.3).stops["sonar_front_left"]
    assert b - a == pytest.approx(0.18)
    tof_a = base.step(0.1, (0, 0, 0), [], clear_ranges(), True, speed=0.3).stops["tof_front"]
    tof_b = slow.step(0.1, (0, 0, 0), [], clear_ranges(), True, speed=0.3).stops["tof_front"]
    assert tof_b == pytest.approx(tof_a)           # the ToFs read every few ms: only the sonars wait


def test_reaction_s_null_is_valid_and_bad_values_are_refused():
    assert parse_nav("reaction_s: null")["reaction_s"] is None
    assert parse_nav("reaction_s: 1")["reaction_s"] == 1
    with pytest.raises(NavConfigError): parse_nav("reaction_s: 2.0")


def test_filter_follows_an_approach_without_smoothing_lag():
    f = RangeFilter()
    vals = [f.update(r) for r in (1.0, 0.9, 0.8, 0.7, 0.6)]
    assert vals[2] == pytest.approx(0.9) and vals[4] == pytest.approx(0.8)   # median only


def test_filter_still_ignores_one_ghost():           # the existing test_filter_ignores_one_ghost stays as it is
    f = RangeFilter(); [f.update(1.0) for _ in range(5)]; assert f.update(0.2) == pytest.approx(1.0)


# ---------- item 5: heading hysteresis; a short wait for something that appears ahead ----------
TWO_GAPS = [(1.0, y / 10) for y in range(-3, 4)] + [(0.8, 1.2), (0.8, -1.2)]   # wall ahead, equal ways out at +-45 deg


def test_choose_heading_keeps_its_side_between_equal_gaps():
    left = choose_heading(TWO_GAPS, 0.0, cfg(), prev=math.radians(40))[0]
    right = choose_heading(TWO_GAPS, 0.0, cfg(), prev=math.radians(-40))[0]
    assert left > 0 > right


def test_choose_heading_without_prev_is_unchanged():
    assert choose_heading(TWO_GAPS, 0.0, cfg())[0] <= 0          # today's tie goes right


def test_forward_waits_for_a_sudden_intruder_then_searches():
    nav = Navigator(cfg(), SENSORS); nav.start_forward(0.0)
    run(nav, 3)
    ds = run(nav, 15, scan=[(0.4, 0.0)], t0=0.3)
    assert [d.state for d in ds[:10]] == ["waiting"] * 10 and all(d.hard_stop and d.v == 0 for d in ds[:10])
    assert ds[-1].state != "waiting"


def test_forward_carries_on_when_the_intruder_leaves():
    nav = Navigator(cfg(), SENSORS); nav.start_forward(0.0)
    run(nav, 3); run(nav, 3, scan=[(0.4, 0.0)], t0=0.3)
    assert run(nav, 3, t0=0.6)[-1].state == "forward"


# ---------- item 8: the obstacle memory ----------
def test_memory_s_default_range_and_off():
    assert parse_nav("")["memory_s"] == 6.0
    assert parse_nav("memory_s: 0")["memory_s"] == 0.0
    with pytest.raises(NavConfigError):
        parse_nav("memory_s: 31")


def test_a_low_thing_seen_ahead_is_still_there_beside():
    # a sonar saw something 0.5 m ahead; R2 turned 90 deg left on the spot: no sensor looks there now,
    # but the memory keeps it on its right
    nav = Navigator(cfg(), SENSORS)
    hit = clear_ranges(sonar_front_left=0.5, sonar_front_right=0.5)
    nav._sense(0.0, [], hit, {n: 0 for n in hit}, _D(), (0.0, 0.0, 0.0))
    pts, _, _ = nav._sense(0.5, [], clear_ranges(), {n: 0 for n in hit}, _D(), (0.0, 0.0, math.pi / 2))
    assert any(abs(x) < 0.45 and -0.8 < y < -0.5 for x, y in pts), pts


def test_memory_off_forgets_at_once():
    nav = Navigator(cfg(memory_s=0.0), SENSORS)
    hit = clear_ranges(sonar_front_left=0.5, sonar_front_right=0.5)
    nav._sense(0.0, [], hit, {n: 0 for n in hit}, _D(), (0.0, 0.0, 0.0))
    pts, _, _ = nav._sense(0.5, [], clear_ranges(), {n: 0 for n in hit}, _D(), (0.0, 0.0, math.pi / 2))
    assert len(pts) == 0


def test_a_mode_change_clears_the_memory():
    nav = Navigator(cfg(), SENSORS)
    hit = clear_ranges(sonar_front_left=0.5, sonar_front_right=0.5)
    nav._sense(0.0, [], hit, {n: 0 for n in hit}, _D(), (0.0, 0.0, 0.0))
    nav.on_mode_change()
    pts, _, _ = nav._sense(0.5, [], clear_ranges(), {n: 0 for n in hit}, _D(), (0.0, 0.0, math.pi / 2))
    assert len(pts) == 0


def test_what_the_lidar_also_sees_is_not_remembered():
    # a person walking past: the lidar sees them too, so the sonar's hit leaves no trail
    nav = Navigator(cfg(), SENSORS)
    hit = clear_ranges(sonar_front_left=0.5, sonar_front_right=0.5)
    scan = [(0.7, y / 100) for y in range(-30, 31, 2)]
    nav._sense(0.0, scan, hit, {n: 0 for n in hit}, _D(), (0.0, 0.0, 0.0))
    pts, _, _ = nav._sense(0.5, [], clear_ranges(), {n: 0 for n in hit}, _D(), (0.0, 0.0, math.pi / 2))
    assert len(pts) == 0, pts


class _D:
    def __init__(self):
        self.events = []


def test_wandering_decisions_carry_the_open_directions():
    nav = Navigator(cfg(), SENSORS)
    nav.wandering = True
    nav.start_forward(0.0)
    wall = [(1.0, y / 20) for y in range(-20, 21)]             # a wall 1 m ahead, open to the sides
    d = nav.step(0.0, (0.0, 0.0, 0.0), wall, clear_ranges(), True)
    dirs = dict((round(math.degrees(h)), c) for h, c in d.open)
    assert sorted(dirs) == [-90, -60, -30, 0, 30, 60, 90]
    assert dirs[0] == pytest.approx(1.0, abs=0.05) and dirs[90] == 3.0 and dirs[-90] == 3.0


def test_not_wandering_no_open_directions():
    nav = Navigator(cfg(), SENSORS)
    nav.start_forward(0.0)
    assert nav.step(0.0, (0.0, 0.0, 0.0), [], clear_ranges(), True).open == []


# ---------- item 2: the bridge's calibrated units and the body's geometry in nav.yaml ----------
def test_limits_follow_the_bridge_units():
    from r2_nav.bridge_units import BridgeUnits
    nav = Navigator(cfg(max_drive_power=10), SENSORS)
    assert nav._limits()[1] == pytest.approx(0.2)
    nav.units = BridgeUnits(drive_per_mps=100.0)
    assert nav._limits()[1] == pytest.approx(0.1)


def test_turn_limit_follows_the_bridge_units():
    from r2_nav.bridge_units import BridgeUnits
    nav = Navigator(cfg(max_turn_deg=34, max_turn_power=30), SENSORS)
    assert nav._limits()[0] == pytest.approx(math.radians(34))       # 30 / 30 = 1 rad/s: the degrees win
    nav.units = BridgeUnits(turn_per_radps=60.0)
    assert nav._limits()[0] == pytest.approx(0.5)


def test_half_width_from_the_config_changes_the_corridor():
    pts = [(1.0, 0.33)]
    assert clearance(pts, 0.0, half_width=0.30) == 3.0 and clearance(pts, 0.0, half_width=0.36) == pytest.approx(1.0)
    assert parse_nav("half_width: 0.30")["half_width"] == 0.30
    # the navigator steers by the corridor (half_width, or the stop circle when that is wider): a post
    # 0.33 m to the side is inside the stop (0.52), so it goes round it even with a narrow body
    assert choose_heading(pts, 0.0, cfg(half_width=0.30))[0] != 0.0
    # a body wider than the stop counts: a post 0.56 m to the side is in the way only for it
    post = [(1.0, 0.56)]
    assert choose_heading(post, 0.0, cfg()) == (0.0, 3.0)                     # straight on, past it
    assert choose_heading(post, 0.0, cfg(half_width=0.60))[0] != 0.0          # round it


def test_geometry_defaults_and_ranges():
    c = parse_nav("")
    assert (c["half_width"], c["reverse_speed"], c["turn_room"]) == (0.36, 0.15, 0.4)
    for bad in ("half_width: 0.6", "reverse_speed: 0.5", "turn_room: 0.1"):
        with pytest.raises(NavConfigError):
            parse_nav(bad)


def test_the_safety_circle_stays_wider_than_the_body():
    with pytest.raises(NavConfigError):
        parse_nav("half_width: 0.45\nsafety_radius: 0.42")


def test_reverse_speed_from_the_config():
    nav = Navigator(cfg(on_blocked="reverse", reverse_speed=0.1), SENSORS)
    nav.set_goal(2.0, 0.0)
    ds = run(nav, 5, ranges=clear_ranges(tof_front=0.2))
    assert ds[0].state == "reversing" and ds[0].v == pytest.approx(-0.1)
    assert Navigator(cfg(reverse_speed=0.1), SENSORS).ladder.reverse_speed == pytest.approx(0.1)


def test_turn_room_from_the_config():
    from r2_nav.nav_core import turn_room
    import numpy as np
    pts = np.array([[0.35, 0.0]])
    assert turn_room(pts) is False and turn_room(pts, room=0.3) is True


def test_a_new_try_keeps_the_units_and_the_memory():
    from r2_nav.bridge_units import BridgeUnits
    nav = Navigator(cfg(), SENSORS)
    units, memory = BridgeUnits(drive_per_mps=80.0), nav.memory
    nav.units = units
    nav.set_goal(2.0, 0.0)
    nav._reset_try_state()
    assert nav.units is units and nav.memory is memory


def test_new_sensors_clear_the_memory():
    # each sensor owns a bit of the memory by its place in the list: a new list would mix them up
    nav = Navigator(cfg(), SENSORS)
    hit = clear_ranges(sonar_front_left=0.5, sonar_front_right=0.5)
    nav._sense(0.0, [], hit, {n: 0 for n in hit}, _D(), (0.0, 0.0, 0.0))
    nav.reconfigure(sensors={n: s for n, s in SENSORS.items() if n != "tof_front_left"})
    assert len(nav.memory.points(0.1, (0.0, 0.0, 0.0))) == 0
    nav.reconfigure(cfg=cfg(memory_s=8.0))                 # a new setting alone keeps it


# ---------- final review S6 ----------
def _arc(s, r, half_deg, n=13):
    """Lidar points round sensor s at r m across +-half_deg of its axis (base_link)."""
    yaw = math.radians(s["yaw_deg"])
    return [(s["x"] + r * math.cos(yaw + math.radians(a)), s["y"] + r * math.sin(yaw + math.radians(a)))
            for a in [-half_deg + 2 * half_deg * k / (n - 1) for k in range(n)]]


def test_lidar_explains_only_what_is_in_the_cone_and_for_a_tof_not_farther():
    from r2_nav.nav_core import lidar_explains
    s = SENSORS["sonar_front_left"]                                   # 30 deg cone
    assert lidar_explains(_arc(s, 0.50, 10), s, 0.50)                 # the lidar sees the same thing
    assert lidar_explains(_arc(s, 0.40, 10), s, 0.50)                 # a bit nearer: still the lidar's
    assert not lidar_explains(_arc(s, 0.50, 18, n=2), s, 0.50)        # 18 deg off the axis: out of the cone
    assert lidar_explains(_arc(s, 0.60, 10), s, 0.50)                 # a sonar is noisy: 0.10 m is the same thing
    assert not lidar_explains(_arc(s, 0.70, 10), s, 0.50)
    t = SENSORS["tof_front"]                                          # 25 deg cone, precise
    assert lidar_explains(_arc(t, 0.50, 10), t, 0.50)
    assert not lidar_explains(_arc(t, 0.60, 10), t, 0.50)             # a sofa 0.10 m behind the box
    assert not lidar_explains(_arc(t, 0.50, 15, n=2), t, 0.50)        # 15 deg off: out of its 12.5 deg half cone


def test_a_low_box_in_front_of_a_sofa_is_still_remembered():
    # the front ToF sees a low box at 0.45 m; the lidar passes over it and sees the sofa 0.10 m behind
    nav = Navigator(cfg(), SENSORS)
    s = SENSORS["tof_front"]
    hit = clear_ranges(tof_front=0.45)
    nav._sense(0.0, _arc(s, 0.55, 12), hit, {n: 0 for n in hit}, _D(), (0.0, 0.0, 0.0))
    assert len(nav.memory.points(0.1, (0.0, 0.0, 0.0))) > 0


def test_turn_room_stays_wider_than_the_body():
    # turning on the spot sweeps at least half the body: a turn_room narrower than that lets the feet hit things
    with pytest.raises(NavConfigError, match="turn_room"):
        parse_nav("turn_room: 0.25")                                   # half_width 0.36 by default
    with pytest.raises(NavConfigError, match="turn_room"):
        parse_nav("half_width: 0.45\nsafety_radius: 0.55\nturn_room: 0.4")
    assert parse_nav("half_width: 0.30\nturn_room: 0.3")["turn_room"] == 0.3


def test_no_progress_is_judged_on_what_is_seen_not_on_the_memory():
    # commands-only odom says R2 moves while it pushes something invisible: the lidar's wall stays 1.5 m
    # ahead. A remembered low box (fixed in odom) seems to come closer as odom moves; it must not count
    # as progress (ScanProgress is "seen by the lidar").
    from r2_nav.nav_core import ScanProgress
    nav = Navigator(cfg(), SENSORS)
    nav.odom_quality, nav.speed = "commands_only", 0.1
    wall = [(1.5, y / 20) for y in range(-6, 7)]
    hit = clear_ranges(sonar_front_left=0.6, sonar_front_right=0.6)
    nav._sense(0.0, wall, hit, {n: 0 for n in hit}, _D(), (0.0, 0.0, 0.0))
    old, caught = ScanProgress(), False
    for k in range(1, 36):
        t = k / 10
        pts, _, _ = nav._sense(t, wall, clear_ranges(), {n: 0 for n in hit}, _D(), (0.1 * t, 0.0, 0.0))
        old_says = old.update(t, 0.1, clearance(pts, 0.0, nav.cfg["half_width"]))   # with the memory
        assert not old_says                                                        # the box hid the push
        caught = caught or nav._no_progress(t)
    assert caught


# ---------- goals from a map plan (B7) ----------

def test_path_goal_updates_keep_the_tries():
    nav = Navigator(cfg(), SENSORS); nav.set_localized(0.0, True); nav.set_path_goal(0.0, 1.0, 0.0, 3.0, False); nav.tries = 2
    nav.set_path_goal(0.1, 1.1, 0.0, 2.9, False); assert nav.tries == 2 and nav.goal == (1.1, 0.0)


def test_a_carrot_is_never_arrived_and_the_final_goal_is():
    nav = Navigator(cfg(), SENSORS); nav.set_localized(0.0, True); nav.set_path_goal(0.0, 0.1, 0.0, 2.0, False)
    assert nav.step(0.0, (0, 0, 0), [], clear_ranges(), True).state != "arrived"
    nav.set_path_goal(0.1, 0.1, 0.0, 0.1, True)
    assert nav.step(0.1, (0, 0, 0), [], clear_ranges(), True).state == "arrived"


def test_progress_uses_the_remaining_path():
    nav = Navigator(cfg(stuck_after_s=3), SENSORS)
    for i in range(60):                                  # carrot always 0.8 m ahead, path getting shorter
        nav.set_localized(i / 10, True); nav.set_path_goal(i / 10, 0.8, 0.0, 6.0 - i * 0.03, False)
        d = nav.step(i / 10, (0, 0, 0), [], clear_ranges(), True)
    assert d.tries == 0


def test_a_stale_path_goal_stops_hard():
    nav = Navigator(cfg(), SENSORS); nav.set_path_goal(0.0, 2.0, 0.0, 2.0, False); nav.set_localized(1.5, True)
    d = nav.step(1.5, (0, 0, 0), [], clear_ranges(), True); assert d.state == "no plan" and d.hard_stop and d.v == 0


def test_a_stale_localized_word_is_lost():                # map_nav died: its last latched True is not enough
    nav = Navigator(cfg(), SENSORS); nav.set_localized(0.0, True)
    nav.set_path_goal(1.2, 2.0, 0.0, 2.0, False)
    d = nav.step(1.2, (0, 0, 0), [], clear_ranges(), True); assert d.state == "localization lost" and d.hard_stop


def test_lost_on_the_map_stops_hard_but_odom_goals_do_not_care():
    nav = Navigator(cfg(), SENSORS); nav.set_path_goal(0.0, 2.0, 0.0, 2.0, False); nav.set_localized(0.0, False)
    d = nav.step(0.1, (0, 0, 0), [], clear_ranges(), True); assert d.state == "localization lost" and d.hard_stop
    nav.set_goal(2.0, 0.0); assert nav.step(0.2, (0, 0, 0), [], clear_ranges(), True).state in ("going", "avoiding")


def test_never_localized_never_moves_to_a_map_goal():    # by default it is not localized
    nav = Navigator(cfg(), SENSORS); nav.set_path_goal(0.0, 2.0, 0.0, 2.0, False)
    d = nav.step(0.0, (0, 0, 0), [], clear_ranges(), True)
    assert d.state == "localization lost" and d.hard_stop and d.v == 0 and nav.goal_source == "map"


def test_an_odom_goal_after_a_map_goal_starts_afresh():
    nav = Navigator(cfg(), SENSORS); nav.set_localized(0.0, True); nav.set_path_goal(0.0, 1.0, 0.0, 3.0, False); nav.tries = 2
    nav.set_goal(2.0, 0.0); assert nav.goal_source == "odom" and nav.tries == 0
    nav.tries = 2; nav.set_path_goal(0.1, 1.0, 0.0, 3.0, False)   # back to the plan: a new goal, tries from 0
    assert nav.goal_source == "map" and nav.tries == 0


# ---------- cancel and give-up latches on plan goals (B7 review) ----------

def _map_nav(nav, t0, steps, x=2.0, remaining=3.0, dt=0.1):
    """map_nav at 5-10 Hz: localized, a fresh plan goal every step; the last decision."""
    d = None
    for i in range(steps):
        t = t0 + i * dt
        nav.set_localized(t, True); nav.set_path_goal(t, x, 0.0, remaining, False)
        d = nav.step(t, (0, 0, 0), [], clear_ranges(), True)
    return d


def test_a_cancel_ignores_plan_goals_until_a_new_goal():
    nav = Navigator(cfg(), SENSORS)
    assert _map_nav(nav, 0.0, 3).v > 0
    nav.cancel_by_user()
    d = _map_nav(nav, 0.3, 10)                           # map_nav keeps sending its plan: R2 stays still
    assert d.v == 0 and nav.goal is None and d.why == "cancelled: waiting for a new goal"
    nav.set_goal(2.0, 0.0)                               # a new goal (odom) clears it
    nav.cancel_by_user(); nav.allow_plan_goals()         # ...and so does a map goal, a route or a mode change
    assert _map_nav(nav, 1.3, 2).v > 0 and nav.goal_source == "map"


def test_an_odom_goal_after_a_cancel_drives():
    nav = Navigator(cfg(), SENSORS); nav.cancel_by_user(); nav.set_goal(2.0, 0.0)
    assert nav.step(0.0, (0, 0, 0), [], clear_ranges(), True).state in ("going", "avoiding")


def _give_up_on_the_plan(nav):
    """Plan goals whose path never gets shorter: tries until it gives up (give_up_after 1, stuck after 1 s)."""
    for i in range(60):
        d = _map_nav(nav, i / 10, 1)
        if d.state == "gave up":
            return i / 10
    raise AssertionError("never gave up")


def test_a_give_up_on_a_plan_goal_in_goto_sticks():
    nav = Navigator(cfg(give_up_after=1, stuck_after_s=1), SENSORS)
    t = _give_up_on_the_plan(nav)
    d = _map_nav(nav, t + 0.1, 20)                       # map_nav keeps sending carrots: no new tries
    assert d.state == "gave up" and d.hard_stop and d.v == 0 and nav.goal is None
    nav.allow_plan_goals()                               # a new map goal / route / mode
    d = _map_nav(nav, t + 2.2, 1); assert d.state in ("going", "avoiding") and d.tries == 0


def test_a_give_up_on_a_plan_goal_in_patrol_goes_on():   # map_nav skips the waypoint; the next plan goal drives
    nav = Navigator(cfg(give_up_after=1, stuck_after_s=1), SENSORS); nav.wandering = True
    t = _give_up_on_the_plan(nav)
    d = _map_nav(nav, t + 0.1, 1); assert d.state in ("going", "avoiding") and d.tries == 0


def test_the_map_block_is_checked():
    assert parse_nav("map: {tier: light, fallback_s: 20}")["map"]["tier"] == "light"
    assert parse_nav("")["map"]["replan_s"] is None
    with pytest.raises(NavConfigError):
        parse_nav("map: {tier: nav2}")          # only auto or light
    with pytest.raises(NavConfigError):
        parse_nav("map: {plan_radius: 5}")


def test_the_map_block_takes_whole_or_decimal_numbers_and_null():
    m = parse_nav("map: {replan_s: 3, downsample: 2, lookahead: 1, off_path_m: 0.6}")["map"]
    assert m["replan_s"] == 3 and m["downsample"] == 2 and m["lookahead"] == 1
    assert m["plan_radius"] == 0.45 and m["fallback_s"] == 15.0       # the rest keep their defaults
    assert parse_nav("map: {replan_s: null, downsample: null}")["map"]["downsample"] is None
    for bad in ("map: {downsample: 1.5}", "map: {fallback_s: null}", "map: {lookahead: true}", "map: {nope: 1}",
                "map: 3", "map: {replan_s: .nan}"):
        with pytest.raises(NavConfigError):
            parse_nav(bad)


# ---------- S11 final review fixes ----------

def test_an_odom_goal_in_goto_keeps_an_old_plan_out():     # I1: an old map goal never takes over again
    nav = Navigator(cfg(), SENSORS)
    assert _map_nav(nav, 0.0, 3).v > 0
    nav.set_odom_goal(-2.0, 0.0, goto=True)
    _map_nav(nav, 0.3, 5)                                # carrots of the old goal (in flight, or loc back)
    assert nav.goal == (-2.0, 0.0) and nav.goal_source == "odom"
    nav.allow_plan_goals()                               # a new map goal, route or mode
    _map_nav(nav, 0.8, 1)
    assert nav.goal_source == "map"


def test_an_odom_goal_in_patrol_does_not_stop_the_route():
    nav = Navigator(cfg(), SENSORS); nav.wandering = True
    nav.set_odom_goal(-2.0, 0.0, goto=False)
    _map_nav(nav, 0.0, 1)
    assert nav.goal_source == "map"


def test_a_repeat_of_the_map_goal_just_reached_is_not_a_new_one():   # M4: one "arrived" sound
    nav = Navigator(cfg(), SENSORS); nav.set_localized(0.0, True); nav.set_path_goal(0.0, 0.1, 0.0, 0.1, True)
    assert "arrived" in nav.step(0.0, (0, 0, 0), [], clear_ranges(), True).events
    nav.set_localized(0.2, True); nav.set_path_goal(0.2, 0.1, 0.0, 0.1, True)    # a carrot in flight
    d = nav.step(0.2, (0, 0, 0), [], clear_ranges(), True)
    assert "arrived" not in d.events and nav.goal is None
    nav.set_localized(0.8, True); nav.set_path_goal(0.8, 0.1, 0.0, 0.1, True)    # later: a goal again
    assert "arrived" in nav.step(0.8, (0, 0, 0), [], clear_ranges(), True).events


def test_another_map_goal_right_after_an_arrival_counts():    # Patrol's next point at once
    nav = Navigator(cfg(), SENSORS); nav.set_localized(0.0, True); nav.set_path_goal(0.0, 0.1, 0.0, 0.1, True)
    assert "arrived" in nav.step(0.0, (0, 0, 0), [], clear_ranges(), True).events
    nav.set_path_goal(0.1, 2.0, 0.0, 2.0, False)
    assert nav.goal == (2.0, 0.0)


# ---------- Nav2 velocity requests: the navigator's safety gate (B13) ----------

from types import SimpleNamespace  # noqa: E402

from r2_nav.nav_core import nav2_request_allowed, twist_of  # noqa: E402


def nav2(**over):
    n = Navigator(cfg(**over), SENSORS); n.set_localized(0.0, True); n.request_allowed = True; return n


def test_nav2_request_ignored_when_not_allowed():
    n = Navigator(cfg(), SENSORS); n.set_localized(0.0, True); n.start_forward(0.0)
    n.set_velocity_request(0.0, 0.3, 0.5); assert n.goal_source != "nav2" and n.forward_th == 0.0


def test_requests_allowed_only_with_a_fresh_nav2_state():
    st = {"tier": "nav2", "state": "following"}
    assert nav2_request_allowed(5.0, "goto", True, st, 4.5)
    assert not nav2_request_allowed(5.0, "goto", True, st, 3.9)                  # /map_nav/state 1.1 s old
    assert not nav2_request_allowed(5.0, "goto", True, None, None)
    assert not nav2_request_allowed(5.0, "forward", True, st, 4.9)
    assert not nav2_request_allowed(5.0, "patrol", False, st, 4.9)
    assert not nav2_request_allowed(5.0, "goto", True, {"tier": "light", "state": "following"}, 4.9)
    assert not nav2_request_allowed(5.0, "goto", True, {"tier": "nav2", "state": "lost"}, 4.9)


def test_a_path_goal_cannot_take_over_from_nav2():
    n = nav2(); n.set_velocity_request(0.0, 0.2, 0.0); n.set_path_goal(0.0, 1.0, 0.0, 1.0, False)
    assert n.goal_source == "nav2"


def test_nav2_request_is_stopped_by_something_inside_the_circle():
    n = nav2(); n.set_velocity_request(0.0, 0.3, 0.0)
    d = n.step(0.05, (0, 0, 0), [(0.4, 0.0)], clear_ranges(), True); assert d.v == 0 and d.hard_stop


def test_nav2_request_is_stopped_by_a_front_sonar():
    n = nav2(); n.set_velocity_request(0.0, 0.3, 0.0)
    d = n.step(0.05, (0, 0, 0), [], clear_ranges(sonar_front_left=0.2), True); assert d.v == 0 and d.hard_stop


def test_a_pure_spin_needs_room_to_turn():
    n = nav2(); n.set_velocity_request(0.0, 0.0, 0.5)
    d = n.step(0.05, (0, 0, 0), [(0.25, 0.25)], clear_ranges(), True); assert d.w == 0 and d.v == 0 and d.hard_stop
    n.set_velocity_request(0.1, 0.0, 0.5)
    assert n.step(0.15, (0, 0, 0), [(2.0, 2.0)], clear_ranges(), True).w > 0


def test_nav2_backup_without_a_view_behind_does_not_move():
    n = Navigator(cfg(), {k: v for k, v in SENSORS.items() if k not in ("sonar_rear", "lidar")})
    n.set_localized(0.0, True); n.request_allowed = True; n.set_velocity_request(0.0, -0.1, 0.0)
    assert n.step(0.05, (0, 0, 0), None, clear_ranges(), True).v == 0


def test_nav2_request_is_clipped_and_goes_stale():
    n = nav2(); n.set_velocity_request(0.0, 5.0, 9.0)
    d = n.step(0.05, (0, 0, 0), [], clear_ranges(), True); assert d.v <= 0.35 and abs(d.w) <= math.radians(15) + 1e-9
    assert n.step(0.4, (0, 0, 0), [], clear_ranges(), True).state == "no request"


def test_nav2_with_a_stale_localized_word_stops():
    n = nav2(); n.set_velocity_request(1.1, 0.2, 0.0)
    assert n.step(1.15, (0, 0, 0), [], clear_ranges(), True).state == "localization lost"


@pytest.mark.parametrize("stamped", [False, True])           # Jazzy Twist, Lyrical TwistStamped
def test_twist_of_reads_both_message_shapes(stamped):
    t = SimpleNamespace(linear=SimpleNamespace(x=0.12, y=0.0, z=0.0), angular=SimpleNamespace(x=0.0, y=0.0, z=-0.2))
    msg = SimpleNamespace(header=SimpleNamespace(frame_id="base_link"), twist=t) if stamped else t
    assert twist_of(msg) == (0.12, -0.2)


def test_nav2_request_stops_on_a_lost_sensor_and_without_auto():
    n = nav2(); n.set_velocity_request(0.0, 0.2, 0.0)
    assert n.step(0.05, (0, 0, 0), [], clear_ranges(), True, lost=["tof_front"]).state == "sensor lost"
    assert n.step(0.1, (0, 0, 0), [], clear_ranges(), False).state == "manual"


def test_a_cancel_holds_against_nav2_requests():
    n = nav2(); n.set_velocity_request(0.0, 0.2, 0.0)
    assert n.step(0.05, (0, 0, 0), [], clear_ranges(), True).v > 0
    n.cancel_by_user()
    for k in range(1, 6):                                       # Nav2 keeps publishing until its goal is cancelled
        n.set_velocity_request(0.05 + 0.1 * k, 0.2, 0.0)
        d = n.step(0.06 + 0.1 * k, (0, 0, 0), [], clear_ranges(), True)
        assert d.v == 0 and n.goal_source != "nav2"
    n.allow_plan_goals()                                        # a new map goal / route / mode lifts it
    n.set_velocity_request(0.7, 0.2, 0.0)
    assert n.step(0.75, (0, 0, 0), [], clear_ranges(), True).v > 0


def test_a_give_up_holds_against_nav2_requests():
    n = nav2(); n.wandering = True; n.wander_give_ups = 3; n.steer(0.0, False)   # Patrol boxed in for good
    n.set_velocity_request(0.0, 0.2, 0.0)
    d = n.step(0.05, (0, 0, 0), [], clear_ranges(), True)
    assert d.v == 0 and d.state == "gave up" and n.gave_up and n.goal_source != "nav2"


@pytest.mark.parametrize("v", [-5.0, -0.3])                     # BackUp asking faster than the light tier backs up
def test_nav2_backup_is_clipped_at_reverse_speed(v):
    n = nav2(); n.set_velocity_request(0.0, v, 0.0)
    d = n.step(0.05, (0, 0, 0), [], clear_ranges(), True)
    assert d.v == pytest.approx(-cfg()["reverse_speed"])


# ---------- B14 fix round: Nav2 after a safety stop, and lost on the map ----------
from r2_nav.nav_core import config_path, nav2_hold_lost  # noqa: E402

BOX = [(0.5, 0.0)]                                      # something 0.5 m ahead: inside R + brake


def _nav2_tick(n, t, scan, v=0.2, pose=(0.0, 0.0, 0.0)):
    n.set_localized(t, True)                            # map_nav keeps saying R2 is localized
    n.set_velocity_request(t, v, 0.0)                   # Nav2 keeps asking to go ahead
    return n.step(t + 0.01, pose, scan, clear_ranges(), True)


def test_a_nav2_safety_stop_runs_the_ladder_to_its_end_before_nav2_drives_again():
    n = nav2(memory_s=0.0)                              # memory off: as if it had forgotten the box
    assert _nav2_tick(n, 0.0, []).v > 0
    d = _nav2_tick(n, 0.1, BOX)
    assert d.v == 0 and d.hard_stop
    out = [_nav2_tick(n, 0.2 + k / 10, []) for k in range(60)]   # the box is no longer seen at all
    wait_ticks = int(cfg()["recover_wait_s"] * 10)
    assert all(o.v == 0 and o.hard_stop and o.state == "waiting" for o in out[:wait_ticks - 1])
    assert any(o.state == "reversing" and o.v == pytest.approx(-cfg()["reverse_speed"]) for o in out)
    assert out[-1].v > 0 and out[-1].state == "nav2"             # the ladder is over: Nav2 drives again


def test_nav2_gives_up_after_give_up_after_blocks_and_holds_until_a_new_goal():
    n = nav2(memory_s=0.0)
    t, states = 0.0, []
    for _ in range(cfg()["give_up_after"] + 1):
        _nav2_tick(n, t, []); t += 0.1
        states.append(_nav2_tick(n, t, BOX).state); t += 0.1
        for _ in range(60):                                       # the ladder runs out
            _nav2_tick(n, t, []); t += 0.1
    assert states[-1] == "gave up" and n.gave_up
    d = _nav2_tick(n, t, [])
    assert d.v == 0 and d.state == "gave up"                      # the latch holds against Nav2
    n.allow_plan_goals()                                          # a new map goal, route or mode
    assert _nav2_tick(n, t + 0.1, []).v > 0


def test_nav2_block_count_starts_again_once_r2_got_away():
    n = nav2(memory_s=0.0)
    _nav2_tick(n, 0.0, BOX)
    assert n.tries == 1
    for k in range(60):
        _nav2_tick(n, 0.1 + k / 10, [])
    _nav2_tick(n, 7.0, BOX, pose=(1.0, 0.0, 0.0))                 # blocked again 1 m further on
    assert n.tries == 1


def test_nav2_hold_lost_while_map_nav_is_lost_or_silent():
    st = lambda s: {"tier": "nav2", "state": s}                   # noqa: E731
    assert nav2_hold_lost(5.0, st("lost"), 4.9, True)
    assert nav2_hold_lost(5.0, st("following"), 4.9, False)        # /map_nav/localized false or stale
    assert nav2_hold_lost(5.0, st("following"), 3.0, True)         # map_nav silent
    assert nav2_hold_lost(5.0, None, None, True)
    for s in ("idle", "route done", "fallback", "off", "no path"):
        assert not nav2_hold_lost(5.0, st(s), 4.9, True)          # an end, or the designed fallback: released
    # map_nav's fallback after fallback_s lost is the light tier's designed wander: released though still lost
    assert not nav2_hold_lost(5.0, st("fallback"), 4.9, False)


def test_a_held_nav2_request_stops_hard_as_localization_lost_and_never_wanders():
    n = nav2(); n.wandering = True
    assert _nav2_tick(n, 0.0, []).v > 0
    n.request_allowed = False
    n.hold_request()                                              # map_nav lost: Nav2's goal cancelled
    n.set_localized(0.2, False)
    n.steer(0.0, False)                                           # the wander's course must not take over
    d = n.step(0.3, (0.0, 0.0, 0.0), [], clear_ranges(), True)
    assert d.v == 0 and d.hard_stop and d.state == "localization lost" and n.goal_source == "nav2"
    n.clear_request()                                             # released (found itself, or fallback)
    assert n.goal_source != "nav2"


def test_the_bench_can_point_every_node_at_its_own_nav_yaml(monkeypatch, tmp_path):
    f = tmp_path / "nav.yaml"
    f.write_text("map: {tier: light}\n")
    monkeypatch.setenv("R2_NAV_CONFIG", str(f))
    assert config_path("/pkg/nav.yaml") == str(f)
    monkeypatch.delenv("R2_NAV_CONFIG")
    assert config_path("/pkg/nav.yaml") in ("/pkg/nav.yaml", os.path.expanduser("~/.config/ros2d2/nav.yaml"))


# ---------- B14 review fixes: Patrol on the nav2 tier holds its latch ----------
def _patrol_nav2_gave_up():
    n = nav2(memory_s=0.0); n.wandering = True; n.nav2_tier = True
    t = 0.0
    for _ in range(cfg()["give_up_after"] + 1):
        _nav2_tick(n, t, []); t += 0.1
        _nav2_tick(n, t, BOX); t += 0.1
        for _ in range(60):
            _nav2_tick(n, t, []); t += 0.1
    assert n.gave_up and n.nav2_gave_up
    n.request_allowed = False
    n.clear_request()                                   # map_nav cancelled: idle, waiting for a new route or mode
    n.map_held = True
    return n, t


def test_patrol_nav2_give_up_is_not_handed_to_the_wander():
    n, t = _patrol_nav2_gave_up()
    for k in range(50):                                 # the wander node keeps sending fresh courses
        n.steer(0.3, False)
        d = n.step(t + k / 10, (0.0, 0.0, 0.0), [], clear_ranges(), True)
        assert d.v == 0 and d.state == "gave up"
    assert n.gave_up and n.forward_th is None


def test_patrol_nav2_cancel_holds_v_zero_until_a_mode_change():
    n = nav2(); n.wandering = True; n.nav2_tier = True
    assert _nav2_tick(n, 0.0, []).v > 0
    n.cancel_by_user()
    n.request_allowed = False
    n.clear_request()
    n.map_held = True                                   # map_nav: idle, "cancelled: waiting for a new goal"
    for k in range(50):
        n.steer(0.3, False)
        assert n.step(0.1 + k / 10, (0.0, 0.0, 0.0), [], clear_ranges(), True).v == 0
    n.on_mode_change(); n.map_held = False              # another mode (map_nav lets go of its hold too)
    n.steer(0.3, False)
    assert n.step(6.0, (0.0, 0.0, 0.0), [], clear_ranges(), True).v > 0


def test_a_mode_change_releases_the_patrol_nav2_give_up():
    n, t = _patrol_nav2_gave_up()
    n.on_mode_change(); n.map_held = False
    n.steer(0.3, False)
    assert n.step(t, (0.0, 0.0, 0.0), [], clear_ranges(), True).v > 0


def test_start_forward_keeps_the_nav2_latch():
    n, _ = _patrol_nav2_gave_up()
    n.start_forward(0.0)
    assert n.gave_up


def test_light_tier_patrol_still_wanders_after_a_cancel():
    n = Navigator(cfg(), SENSORS); n.wandering = True     # nav2_tier False: today's behaviour
    n.cancel_by_user(); n.map_held = True
    n.steer(0.0, False)
    assert n.step(0.0, (0.0, 0.0, 0.0), [], clear_ranges(), True).v > 0


def test_a_lost_hold_drops_the_ladder():
    n = nav2(memory_s=0.0)
    _nav2_tick(n, 0.0, BOX)
    assert n.nav2_ladder.active
    n.hold_request()
    assert not n.nav2_ladder.active                     # found again later: no reverse without Nav2 asking


# ---------- S12 final review: a give-up that is not Nav2's does not lock Nav2 out ----------
from r2_nav.nav_core import WANDER_STOPPED, patrol_map_held  # noqa: E402


def _odom_goal_gave_up():
    n = Navigator(cfg(give_up_after=2), SENSORS); n.nav2_tier = True; n.set_localized(0.0, True)
    n.set_goal(2.0, 0.0)                                # Go to a point, an odom goal (R2 not localized yet)
    t = 0.0
    for _ in range(3):                                  # blocked, freed, blocked again: it gives up
        run(n, 3, ranges=clear_ranges(tof_front=0.2), t0=t); t += 0.3
        run(n, 15, t0=t); t += 1.5
    assert n.gave_up and not n.nav2_gave_up and n.goal is None
    return n, t


def test_an_odom_goal_give_up_does_not_lock_out_nav2_on_a_map_goal():
    n, t = _odom_goal_gave_up()
    n.nav2_gate(allowed=True, held=False)               # a map goal: map_nav follows Nav2's plan
    n.set_localized(t, True)
    n.set_velocity_request(t, 0.2, 0.0)
    d = n.step(t + 0.05, (0.0, 0.0, 0.0), [], clear_ranges(), True)
    assert n.goal_source == "nav2" and d.v > 0 and d.state == "nav2"


def test_a_wander_give_up_does_not_lock_out_nav2_when_it_takes_patrol():
    n = Navigator(cfg(), SENSORS); n.nav2_tier = True; n.wandering = True; n.set_localized(0.0, True)
    n.wander_give_ups = 3; n.steer(0.0, False)          # the wander before the first localization: boxed in
    assert n.gave_up == WANDER_STOPPED
    n.nav2_gate(allowed=True, held=False)               # localized: map_nav starts following the route
    n.set_velocity_request(0.1, 0.2, 0.0)
    d = n.step(0.15, (0.0, 0.0, 0.0), [], clear_ranges(), True)
    assert n.goal_source == "nav2" and d.v > 0


def test_nav2_own_give_up_holds_across_the_take_over_edge():
    n, t = _patrol_nav2_gave_up()
    n.nav2_gate(allowed=False, held=False)
    n.nav2_gate(allowed=True, held=False)               # map_nav follows again, no new goal, route or mode
    n.set_velocity_request(t, 0.2, 0.0)
    d = n.step(t + 0.05, (0.0, 0.0, 0.0), [], clear_ranges(), True)
    assert d.v == 0 and d.state == "gave up" and n.nav2_gave_up and n.goal_source != "nav2"


def test_a_cancel_holds_across_the_take_over_edge():
    n = nav2(); n.request_allowed = False; n.nav2_tier = True
    n.cancel_by_user()
    n.nav2_gate(allowed=True, held=False)
    n.set_velocity_request(0.1, 0.2, 0.0)
    assert n.step(0.15, (0.0, 0.0, 0.0), [], clear_ranges(), True).v == 0 and n.goal_source != "nav2"


def test_nav2_gate_holds_clears_and_takes_over():
    n = nav2(); n.set_velocity_request(0.0, 0.2, 0.0)
    n.nav2_gate(allowed=False, held=True)               # lost on the map: hard stop, still Nav2's
    assert n.request is None and n.goal_source == "nav2" and not n.request_allowed
    n.nav2_gate(allowed=False, held=False)              # released: Nav2 no longer drives
    assert n.goal_source == "odom"
    n.start_forward(0.0)
    n.nav2_gate(allowed=True, held=False)               # take-over: no wander course drives meanwhile
    assert n.forward_th is None and n.request_allowed


def test_patrol_map_held_needs_nav2_patrol_a_fresh_state_and_held_true():
    st = {"tier": "nav2", "state": "idle", "held": True}
    assert patrol_map_held(5.0, "nav2", "patrol", st, 4.5)
    assert not patrol_map_held(5.0, "nav2", "patrol", st, 5.0 - 1.1)        # map_nav silent: stale
    assert not patrol_map_held(5.0, "light", "patrol", st, 4.9)              # the light tier never holds
    assert not patrol_map_held(5.0, "nav2", "goto", st, 4.9)                 # Patrol only
    assert not patrol_map_held(5.0, "nav2", "patrol", dict(st, held=False), 4.9)
    assert not patrol_map_held(5.0, "nav2", "patrol", dict(st, held="yes"), 4.9)
    assert not patrol_map_held(5.0, "nav2", "patrol", None, None)


def test_anything_inside_the_safety_circle_in_front_stops_it():
    # 2026-12-19: points inside the circle 60-90 deg to a side did not stop R2. Driving forward
    # brings every point of the front half closer: the whole front half is watched
    from r2_nav.nav_core import inside_ahead
    cone = parse_nav("")["safety_cone_deg"]
    a = math.radians(75)
    assert inside_ahead([(0.4 * math.cos(a), 0.4 * math.sin(a))], 0.55, cone) is not None
    assert inside_ahead([(0.4 * math.cos(a), -0.4 * math.sin(a))], 0.55, cone) is not None
    assert inside_ahead([(-0.3, 0.2)], 0.55, cone) is None          # behind: going forward leaves it


# ---------- 2026-12-19 on the droid: blocked, Go forward went the harder way ----------
def _ring(r, a0, a1):
    return [(r * math.cos(math.radians(a)), r * math.sin(math.radians(a))) for a in range(a0, a1 + 1, 3)]


# blocked ahead; at 60 deg left a bit more room (1.0 m) than at 60 right (0.7 m), but past 80 deg
# right it is wide open (a wall straight ahead, inside the circle): the old rule (compare +-60 only) turned left, into the harder way
HARD_LEFT = wall_ahead() + _ring(1.0, 25, 180) + _ring(1.0, -180, -125) + _ring(0.7, -55, -25)


def test_blocked_it_turns_towards_the_most_open_way_it_sees():
    nav = Navigator(cfg(**NO_LADDER), SENSORS)
    nav.start_forward(0.0)
    d = run(nav, 3, scan=HARD_LEFT)[-1]
    assert d.state == "searching" and d.w < 0                  # right, towards the open side


def test_it_does_not_leave_the_search_by_the_first_narrow_gap():
    nav = Navigator(cfg(**NO_LADDER), SENSORS)
    nav.start_forward(0.0)
    run(nav, 3, scan=HARD_LEFT)
    assert nav.searching
    # turned a little: 0.9 m free ahead (more than circle + search_free, 0.85) but far less than the
    # open way it saw: it keeps turning
    d = run(nav, 2, pose=(0.0, 0.0, -0.3), scan=[(0.9, y / 20) for y in range(-12, 13)], t0=1.0)[-1]
    assert nav.searching and d.state == "searching"
    d = run(nav, 3, pose=(0.0, 0.0, -1.6), scan=[], t0=2.0)[-1]      # facing the open way: off it goes
    assert not nav.searching


def test_go_forward_heads_for_the_freer_way_not_only_away_from_the_circle():
    # 2026-12-19: something 1.2 m ahead counted as "free" (beyond circle + slow_from), so it kept
    # its course towards it while 30 deg left was open far away
    c = cfg()
    pts = [(1.2, y / 20) for y in range(-8, 9)] + [(1.6 * math.cos(a), 1.6 * math.sin(a))
                                                   for a in [math.radians(-d) for d in range(30, 91, 3)]]
    h, _ = choose_heading(pts, 0.0, c)
    assert math.degrees(h) >= 20                                   # left, towards the open side
    h2, _ = choose_heading([], 0.0, c)
    assert h2 == 0.0                                               # nothing anywhere: straight on


# ---------- 2026-12-19 review: what the droid did on the day ----------

# the owner's ~/.config/ros2d2/nav.yaml on 2026-12-19
PI_CFG = dict(safety_radius=0.43, slow_from=0.4, max_speed=0.25, max_turn_deg=30, turn_room=0.4, half_width=0.36)


def test_corridor_is_what_stops_it():
    assert corridor(cfg(**PI_CFG)) == pytest.approx(0.40)


def test_a_post_just_inside_the_stop_circle_is_not_free():
    post = [(1.0, -0.38 + dy) for dy in (-0.01, 0.0, 0.01)]
    h, c = choose_heading(post, 0.0, cfg(**PI_CFG))
    assert not (h == 0.0 and c == pytest.approx(3.0))      # straight on is not 3 m free past that post


def test_a_tie_behind_goes_to_the_side_with_more_room():
    # with the wider corridor only the bearings behind were open: -170 and +170 tied, the first in
    # the list won and R2 turned right, towards what was on its right (the owner saw that on the day)
    from r2_nav.nav_core import best_way_out
    pts = [(0.45, y / 20) for y in range(-12, 13)] + [(0.2 + k / 10, -0.5) for k in range(10)]
    sees = lambda b: abs(math.degrees(b)) <= 100 or abs(math.degrees(b)) >= 170
    b, _ = best_way_out(pts, 0.52, sees)
    assert b > 0                                              # left, the side with more room
    mirror = [(x, -y) for x, y in pts]
    b, _ = best_way_out(mirror, 0.52, sees)
    assert b < 0


def test_brake_speed_takes_the_faster():
    assert brake_speed(0.07, 0.18) == pytest.approx(0.18)
    assert brake_speed(0.2, 0.05) == pytest.approx(0.2)
    assert brake_speed(0.07, None) == pytest.approx(0.07)
    assert brake_speed(0.07, float("nan")) == pytest.approx(0.07)


def test_measured_speed_grows_the_circle():
    nav = Navigator(cfg(**PI_CFG), SENSORS)
    nav.set_goal(2.0, 0.0)
    pts = [(0.45, 0.0)]       # R 0.43, brake_decel 0.25, INSIDE_MARGIN 0.03: stops inside 0.465 at 0.18 m/s, 0.41 at 0.07
    d = nav.step(0.0, (0, 0, 0), pts, clear_ranges(), True, speed=brake_speed(0.07, 0.18))
    assert d.v == 0.0 and "safety circle" in d.why       # measured 2026-12-19: state "turning", why "...keeping the safety circle clear..."
    nav2 = Navigator(cfg(**PI_CFG), SENSORS)
    nav2.set_goal(2.0, 0.0)
    assert nav2.step(0.0, (0, 0, 0), pts, clear_ranges(), True, speed=0.07).v > 0.0   # asked speed alone: it drives on


def test_nan_pose_is_no_odometry():
    nav = Navigator(cfg(), SENSORS)
    nav.set_goal(2.0, 0.0)
    d_nan = nav.step(0.0, (float("nan"), 0.0, 0.0), [], clear_ranges(), True)
    d_none = Navigator(cfg(), SENSORS); d_none.set_goal(2.0, 0.0)
    assert d_nan.state == d_none.step(0.0, None, [], clear_ranges(), True).state == "no odom" and d_nan.v == 0.0


# ---------- which sensor stopped it (stopped_by) ----------

HIGH = FLOOR + 0.03 / math.sin(math.radians(40))
LOW = FLOOR - 0.03 / math.sin(math.radians(40))


def going(**over):
    nav = Navigator(cfg(**over), SENSORS)
    nav.set_goal(2.0, 0.0)
    run(nav, 1)                                                          # it has seen the floor
    return nav


def test_a_step_stops_it_and_names_the_floor_sensor():
    d = run(going(), 1, ranges=clear_ranges(tof_floor=HIGH + 0.02), t0=0.1)[-1]
    assert d.v == 0 and d.stopped_by == {"sensor": "tof_floor", "why": "no floor", "reading": HIGH + 0.02,
                                         "limits": [pytest.approx(LOW), pytest.approx(HIGH)]}
    d = run(going(), 1, ranges=clear_ranges(tof_floor=None), t0=0.1)[-1]
    assert d.stopped_by["why"] == "no floor" and d.stopped_by["reading"] is None
    d = run(going(), 1, ranges=clear_ranges(tof_floor=LOW - 0.02), t0=0.1)[-1]
    assert d.stopped_by["why"] == "something low"


def test_a_front_sensor_stop_is_named_with_its_stop_distance():
    d = run(going(), 1, ranges=clear_ranges(tof_front=0.25, tof_front_left=0.30), t0=0.1)[-1]
    assert d.v == 0 and d.stopped_by == {"sensor": "tof_front", "why": "too close", "reading": 0.25,
                                         "limits": d.stops["tof_front"]}


def test_a_lidar_point_inside_the_circle_names_the_lidar():
    d = run(going(), 1, scan=[(0.45, 0.0)], t0=0.1)[-1]
    assert d.v == 0 and d.stopped_by["sensor"] == "lidar" and d.stopped_by["why"] == "inside the safety circle"
    assert d.stopped_by["reading"] == pytest.approx(0.45) and d.stopped_by["limits"] == pytest.approx(0.55)


def test_floor_and_lidar_at_once_name_the_floor():
    d = run(going(), 1, scan=[(0.45, 0.0)], ranges=clear_ranges(tof_floor=None, tof_front=0.2), t0=0.1)[-1]
    assert d.stopped_by["sensor"] == "tof_floor"


def test_what_only_the_memory_keeps_is_not_blamed_on_the_lidar():
    nav = going()
    run(nav, 3, ranges=clear_ranges(sonar_front_left=0.2), t0=0.1)
    d = run(nav, 1, t0=0.4)[-1]                                          # its echo is lost: the memory keeps it
    assert d.v <= 0 and d.stopped_by["sensor"] == "memory"


def test_driving_freely_has_no_stopped_by():
    d = run(going(), 1, t0=0.1)[-1]
    assert d.v > 0 and d.stopped_by is None
    nav = Navigator(cfg(), SENSORS)                                      # turning to a goal on its left,
    nav.set_goal(0.0, 2.0)                                               # something 0.6 m ahead does not stop it
    d = run(nav, 1, scan=[(0.6, 0.0)])[-1]
    assert d.w > 0 and d.stopped_by is None
    nav = Navigator(cfg(), SENSORS)                                      # nowhere to go: nothing stops it
    assert run(nav, 1, scan=[(0.45, 0.0)])[-1].stopped_by is None


@pytest.mark.parametrize("ladder", [{}, NO_LADDER])
def test_go_forward_names_it_too(ladder):
    nav = Navigator(cfg(**ladder), SENSORS)
    nav.start_forward(0.0)
    run(nav, 1)
    d = run(nav, 1, ranges=clear_ranges(tof_floor=None), t0=0.1)[-1]
    assert d.v <= 0 and d.stopped_by["sensor"] == "tof_floor"


def test_state_json_carries_stopped_by_and_floor_limits():
    d = run(going(), 1, ranges=clear_ranges(tof_floor=None), t0=0.1)[-1]
    s = json.loads(state_json(d, (2, 0), None, {}, {}))
    assert s["floor"] == {"tof_floor": [round(LOW, 3), round(HIGH, 3)]}
    assert s["stopped_by"] == {"sensor": "tof_floor", "why": "no floor", "reading": None, "limits": [round(LOW, 3), round(HIGH, 3)]}
    s = json.loads(state_json(run(going(), 1, t0=0.1)[-1], (2, 0), None, {}, {}))
    assert s["stopped_by"] is None and "tof_floor" in s["floor"]


# ---------- turning on the spot: the room is checked at every step, not only when the turn starts ----------
BESIDE = [(-0.10, 0.35)]              # inside turn_room (0.40), beside and a little behind: not "ahead"


def test_a_search_turn_stops_when_something_comes_inside_the_room_to_turn():
    nav = Navigator(cfg(**NO_LADDER), SENSORS)
    nav.start_forward(0.0)
    d = run(nav, 3, scan=wall_ahead())[-1]
    assert d.state == "searching" and d.w != 0 and not d.no_turn
    d = run(nav, 1, scan=wall_ahead() + BESIDE, t0=0.3)[-1]
    assert d.w == 0 and d.v == 0 and d.no_turn and d.state == "stuck", (d.state, d.why)
    d = run(nav, 1, scan=wall_ahead(), t0=0.4)[-1]              # it went away: the search goes on
    assert d.state == "searching" and d.w != 0


def test_wander_does_not_turn_to_a_new_course_without_room():
    nav = Navigator(cfg(**NO_LADDER), SENSORS)
    nav.wandering = True
    nav.steer(2.5, False)
    assert run(nav, 1)[-1].state == "turning"
    for d in run(nav, 5, scan=BESIDE, t0=0.1):                  # it may drive on ahead, away from it
        assert d.state != "turning" and (d.w == 0 or d.v >= 0.03), (d.state, d.why)
    for d in run(nav, 5, scan=BESIDE + wall_ahead(), t0=0.6):   # nor that way: it stays still
        assert d.w == 0 and d.v == 0 and d.no_turn, (d.state, d.why)


@pytest.mark.parametrize("goal, scan", [((-2.0, 0.5), []), ((3.0, 0.0), [(0.45, 0.0)])])
def test_goto_does_not_turn_on_the_spot_without_room(goal, scan):
    # a goal behind, and the turn that follows a stop
    nav = Navigator(cfg(on_blocked="turn"), SENSORS)
    nav.set_goal(*goal)
    assert run(nav, 1, scan=scan)[-1].w != 0
    d = run(nav, 1, scan=scan + BESIDE, t0=0.1)[-1]
    assert d.w == 0 and abs(d.v) < 0.03 and d.no_turn and d.state == "stuck", (d.state, d.why)


def test_goto_without_room_to_turn_ends_giving_up():
    c = cfg()
    nav = Navigator(c, SENSORS)
    nav.set_goal(-2.0, 0.5)
    out = run(nav, int((c["give_up_after"] + 2) * c["stuck_after_s"] * 10), scan=BESIDE)
    assert any(d.state == "gave up" for d in out)
    assert all(d.w == 0 for d in out)


def test_driving_ahead_beside_something_still_steers():
    # a table leg beside it while it drives on: that is not a turn on the spot
    nav = Navigator(cfg(), SENSORS)
    nav.set_goal(3.0, 0.6)
    d = run(nav, 3, scan=[(-0.05, -0.38)])[-1]
    assert d.v >= 0.03 and d.w > 0 and not d.no_turn


# ---------- 2026-12-29: the feet push and R2 does not move ----------
def test_foot_jams_reads_the_bridges_line():
    from r2_nav.nav_core import foot_jams
    assert foot_jams('{"want": 0.0, "jams": 0, "turn_jams": 2, "warning": ""}') == (0, 2)
    assert foot_jams('{"want": 0.0, "warning": ""}') == (0, 0)          # a bridge from before
    for bad in ('{"want": null, "jams": 3, "warning": "x"}', "", "[1]", "nonsense"):
        assert foot_jams(bad) is None


def test_the_feet_slip_turning_one_way_it_tries_the_other_way_once():
    nav = Navigator(cfg(**NO_LADDER), SENSORS)
    nav.start_forward(0.0)
    d = run(nav, 5, scan=wall_ahead())[-1]
    first = math.copysign(1, d.w)
    assert d.state == "searching"
    nav.turn_jams = 1                                           # at the first jam: it kept on the same way (2026-12-31)
    out = run(nav, 10, scan=wall_ahead(), t0=1.0)
    assert "R2 does not turn" in out[0].why and all(d.w * first < 0 and d.v == 0 for d in out)   # and it stays that way
    nav.turn_jams = 0                                           # free: it goes on turning, no swinging back
    assert run(nav, 5, scan=wall_ahead(), t0=2.0)[-1].w * first < 0


def test_slipping_in_a_curve_it_looks_for_a_way_out_the_other_way():
    # 2026-12-31: going round to a freer way it pushed the same way 3 times and gave up
    for asked in (0.5, -0.5):
        nav = Navigator(cfg(**NO_LADDER), SENSORS)
        nav.start_forward(0.0)
        assert run(nav, 3)[-1].state == "forward"
        nav.jam_side, nav.turn_jams = (1 if asked > 0 else -1), 1
        d = run(nav, 3, scan=wall_ahead(), t0=0.3)
        assert d[-1].state == "searching" and all(x.w * asked < 0 and x.v == 0 for x in d), (d[-1].state, d[-1].why)
        nav.turn_jams = 2                                       # and that way too: no swinging back and forth
        assert run(nav, 3, scan=wall_ahead(), t0=0.6)[-1].w * asked < 0


def test_a_jam_of_the_way_it_turned_before_does_not_turn_it_back():
    # 2026-12-31 12:46: it wanted right, the feet still pushed left and jammed: "the other way" was left again
    nav = Navigator(cfg(**NO_LADDER), SENSORS)
    nav.start_forward(0.0)
    way = math.copysign(1, run(nav, 5, scan=wall_ahead())[-1].w)
    nav.jam_side, nav.turn_jams = -way, 1
    assert all(d.w * way > 0 for d in run(nav, 5, scan=wall_ahead(), t0=0.5))


def test_foot_turn_reads_the_way_the_feet_push():
    from r2_nav.nav_core import foot_turn
    assert [foot_turn('{"turn": %s}' % u) for u in ("40", "-16", "0", "null")] == [1, -1, 0, 0]
    assert foot_turn("nonsense") == foot_turn("[1]") == foot_turn('{"warning": "x"}') == 0


def test_the_other_way_only_with_room():
    nav = Navigator(cfg(**NO_LADDER), SENSORS)
    nav.start_forward(0.0)
    run(nav, 3, scan=wall_ahead())
    nav.turn_jams = 2
    for d in run(nav, 5, scan=wall_ahead() + BESIDE, t0=0.3):   # something beside it: nothing turns
        assert d.w == 0 and d.v == 0 and d.no_turn


def test_pushing_ahead_without_moving_it_looks_for_another_way():
    nav = Navigator(cfg(**NO_LADDER), SENSORS)
    nav.start_forward(0.0)
    assert run(nav, 5)[-1].state == "forward"
    nav.jams = 2
    d = run(nav, 2, t0=0.5)[-1]
    assert d.v <= 0 and d.state != "forward", (d.state, d.why)


# ---------- 2026-12-31: turning from standing jams (the omni wheels' rollers on the floor); rolling it does not ----------
LIDAR_ONLY = {"lidar": dict(type="rplidar_c1", x=0.47, y=0.0, yaw_deg=0.0, fov_deg=200.0, enabled=True)}


def _jammed(scan, came=0.0, **over):
    """Go forward searching on the spot at x = came (it drove there from 0), and the turn to the left has just jammed."""
    nav = Navigator(cfg(**{**BODY, **NO_LADDER, "allow_reverse": True, **over}), LIDAR_ONLY)
    nav.start_forward(0.0)
    t = 0.0
    for k in range(int(came / 0.02) + 1):
        nav.step(t, (0.02 * k, 0.0, 0.0), scan, {}, True, speed=0.2)
        t += 0.1
    nav.searching, nav.search_dir, nav.last_th, nav.curve_th = True, 1, 0.0, None
    nav.jam_side, nav.turn_jams = 1, 1
    return nav, t


def test_a_jammed_turn_goes_out_rolling_round_a_curve():
    nav, t = _jammed([(1.5, 0.05 * k) for k in range(-8, 9)])
    d = nav.step(t, (0.0, 0.0, 0.0), [(1.5, 0.05 * k) for k in range(-8, 9)], {}, True)
    assert d.state == "forward" and d.v > 0 and d.w == 0, (d.state, d.why)          # rolling first
    d = nav.step(t + 0.4, (0.05, 0.0, 0.0), [(1.45, 0.05 * k) for k in range(-8, 9)], {}, True, speed=0.15)
    assert d.v > 0 and d.w != 0, (d.state, d.why)                                      # ...and then the turn


def test_with_no_curve_free_it_goes_back_over_its_own_steps_only():
    wall = [(0.75, 0.05 * k) for k in range(-30, 31)]
    nav, t = _jammed(wall, came=0.3)
    nav.step(t, (0.3, 0.0, 0.0), wall, {}, True)                                       # it decides, standing
    d = nav.step(t + 0.1, (0.3, 0.0, 0.0), wall, {}, True)
    assert d.state == "backing up" and d.v < 0, (d.state, d.why)
    d = nav.step(t + 1.0, (0.24, 0.0, 0.0), wall, {}, True)
    assert d.v < 0 and d.w != 0                                                        # it turns as it rolls
    d = nav.step(t + 1.5, (0.19, 0.0, 0.0), wall, {}, True)
    assert d.v >= 0 and d.state == "searching"                                         # 10 cm, no more

    nav, t = _jammed(wall)                                                             # it did not come from behind
    assert all(nav.step(t + 0.1 * k, (0.0, 0.0, 0.0), wall, {}, True).v >= 0 for k in range(10))
    nav, t = _jammed(wall, came=0.3)                                                   # too long ago: somebody may be there
    assert all(nav.step(t + 30.0 + 0.1 * k, (0.3, 0.0, 0.0), wall, {}, True).v >= 0 for k in range(5))
    nav, t = _jammed(wall, came=0.3, allow_reverse=False)
    assert all(nav.step(t + 0.1 * k, (0.3, 0.0, 0.0), wall, {}, True).v >= 0 for k in range(5))


def test_rolling_and_the_way_closes_it_goes_round_a_tight_curve_without_stopping():
    # a wall 1.2 m ahead that goes on to the right: the wide curves do not fit any more, a slow one to the left does
    wall = [(1.2, 0.05 * k) for k in range(-40, 9)] + [(0.05 * k, -0.9) for k in range(-10, 25)]
    nav = Navigator(cfg(**{**BODY, **NO_LADDER}), LIDAR_ONLY)
    nav.start_forward(0.0)
    nav.step(0.0, (0.0, 0.0, 0.0), wall, {}, True, speed=0.25)
    nav.speed = 0.25
    assert nav._tighten(wall, 0.0) is not None
    assert nav.curve_side == 1 and nav.tight and not nav.searching
    nav.speed = 0.0                                                                    # standing: not this way
    assert nav._tighten(wall, 0.0) is None
    closed = wall + [(0.05 * k, 0.6) for k in range(-10, 25)]                          # nowhere to go round
    nav.speed = 0.25
    assert nav._tighten(closed, 0.0) is None


def _searching_left(scan):
    nav = Navigator(cfg(**{**BODY, **NO_LADDER, "allow_reverse": True}), LIDAR_ONLY)
    nav.start_forward(0.0)
    nav.step(0.0, (0.0, 0.0, 0.0), scan, {}, True)
    nav.searching, nav.search_dir, nav.last_th, nav.search_need = True, 1, 0.0, 1.1
    return nav


def test_one_bad_scan_does_not_turn_it_away_from_the_way_out():
    ahead = [(0.9, 0.02 * k) for k in range(-40, 20)]
    bad = ahead + [(0.50, 0.30), (0.48, 0.31)]                      # for one scan, something by its left side
    nav = _searching_left(ahead)
    assert nav.step(0.1, (0.0, 0.0, 0.0), ahead, {}, True).w > 0
    nav.lidar_memory.see = lambda *a: []
    d = nav.step(0.2, (0.0, 0.0, 0.0), bad, {}, True)
    assert d.w == 0 and nav.search_dir == 1, (d.w, d.why)           # still a moment...
    d = nav.step(0.3, (0.0, 0.0, 0.0), ahead, {}, True)
    assert d.w > 0 and nav.search_dir == 1                          # ...and on to the way out
    for k in range(8):                                              # it stays: then it is a wall
        nav.step(0.4 + 0.1 * k, (0.0, 0.0, 0.0), bad, {}, True)
    assert nav.search_dir == -1


def test_a_turn_counts_that_it_goes_forward():
    beside = [(0.64, -0.26)]                                        # in front, to its right
    left, right = nav_core.turn_creep(beside, cfg(**BODY))
    assert right < nav_core.turn_free(beside, cfg(**BODY))[1] and right < left


# ---------- 2026-12-29: round in a curve, as it is driven by hand, instead of stopping to turn ----------
BODY = dict(half_width=0.38, safety_radius=0.66, max_speed=0.3, max_turn_deg=30, slow_from=0.4,
            body=dict(front=0.58, front_half_width=0.25, feet_front=0.21, feet_back=0.18, margin=0.08))


def _wall(x, y0, y1):
    n = int(abs(y1 - y0) / 0.05) + 1
    return [(x, y0 + (y1 - y0) * i / (n - 1)) for i in range(n)]


def test_it_goes_round_to_the_freer_way_without_stopping():
    from r2_nav.nav_core import clearance, corridor
    c = cfg(**dict(BODY, **NO_LADDER))
    nav = Navigator(c, SENSORS)
    nav.start_forward(0.0)
    wall = _wall(2.2, -3.0, 1.0)                                # closed ahead and to the right, open to the left
    x = y = th = v = 0.0
    states, t = [], 0.0
    for _ in range(120):
        co, si = math.cos(th), math.sin(th)
        pts = [(co * (a - x) + si * (b - y), -si * (a - x) + co * (b - y)) for a, b in wall]
        d = nav.step(t, (x, y, th), pts, clear_ranges(), True, speed=v)
        states.append(d.state)
        v += max(-0.025, min(0.025, d.v - v))
        th += d.w * 0.1
        x, y, t = x + v * math.cos(th) * 0.1, y + v * math.sin(th) * 0.1, t + 0.1
    assert set(states) == {"forward"}                           # never on the spot
    assert math.degrees(th) > 30 and math.hypot(x, y) > 2.0, (x, y, math.degrees(th))
    assert clearance(pts, 0.0, corridor(c)) > 1.5


def test_a_curve_that_does_not_fit_is_not_taken():
    from r2_nav.nav_core import curve_free
    c = cfg(**BODY)
    left = math.radians(60)
    assert curve_free([], 0.2, 0.0, 0.3, math.radians(30), left, c) == 3.0
    assert curve_free(_wall(2.5, -2, 2), 0.2, 0.0, 0.3, math.radians(30), left, c) is not None
    assert curve_free(_wall(1.0, -2, 2), 0.2, 0.0, 0.3, math.radians(30), left, c) is None      # too near to go round
    beside = [(0.5, 0.75), (0.6, 0.75), (0.7, 0.75)]            # a box where the front would swing
    assert curve_free(beside, 0.2, 0.0, 0.3, math.radians(30), left, c) is None


def test_standing_still_it_does_not_start_a_curve():
    c = cfg(**dict(BODY, **NO_LADDER))
    nav = Navigator(c, SENSORS)
    nav.start_forward(0.0)
    d = nav.step(0.0, (0, 0, 0), _wall(1.3, -3, 1.0), clear_ranges(), True, speed=0.0)
    assert nav.curve_th is None and "going round" not in d.why


def test_explore_settings_and_top_speed():
    from r2_nav.nav_core import DEFAULTS, explore_param_error
    assert DEFAULTS["explore"] == {"max_speed": 0.20, "radius": 8, "max_minutes": 15, "go_back": False}
    assert parse_nav("explore: {radius: 4}")["explore"] == {**DEFAULTS["explore"], "radius": 4}
    for bad in ("max_speed: 0.5", "radius: 1", "max_minutes: 0", "go_back: 1", "speed: 0.1"):
        with pytest.raises(NavConfigError):
            parse_nav(f"explore: {{{bad}}}")
    assert explore_param_error("max_speed", 0.3) is None and explore_param_error("go_back", False) is None
    nav = Navigator(cfg(), SENSORS)
    before = nav._limits()[1]
    nav.exploring = True
    assert nav._limits()[1] == pytest.approx(0.20) and before > 0.20


def test_low_points_near_and_repeated_one_each_in_odom():
    nav = Navigator(cfg(memory_s=30.0), SENSORS)
    name, s = next((n, s) for n, s in SENSORS.items() if s["type"] in ("hcsr04", "vl53l0x") and s.get("pitch_deg", 0) < 20)
    pose = (2.0, 1.0, math.pi / 2)                    # R2 looks along +y
    for i in range(5):                                # not exploring: nothing
        nav._remember(i * 0.1, pose, None, {name: 0.4})
    assert nav.low_points(1.0) == []
    nav.exploring = True
    nav._remember(1.0, pose, None, {name: 0.4})       # once or twice: it may be a ghost echo
    nav._remember(1.1, pose, None, {name: 0.4})
    assert nav.low_points(1.1) == []
    for i in range(4):
        nav._remember(1.2 + i * 0.1, pose, None, {name: 0.4})
        nav._remember(1.2 + i * 0.1, pose, None, {name: 1.0})     # too far for a sonar to say where
    (x, y), = nav.low_points(2.0)
    a = math.radians(s["yaw_deg"])
    ahead, left = s["x"] + 0.4 * math.cos(a), s["y"] + 0.4 * math.sin(a)
    assert (x, y) == pytest.approx((2.0 - left, 1.0 + ahead))
    assert nav.low_points(40.0) == []
    for i in range(3):                                # back at it later: said again, and while he looks at it
        nav._remember(40.0 + i * 0.1, pose, None, {name: 0.4})
    nav._remember(65.0, pose, None, {name: 0.4})
    assert len(nav.low_points(90.0)) == 1 and nav.low_points(96.0) == []
    assert nav.memory.decay_s == 6.0                  # shorter than nav.yaml's 30 s, only here
    nav.exploring = False
    nav._remember(41.0, pose, None, {name: 0.4})
    assert nav.memory.decay_s == 30.0


def test_the_steps_back_wait_for_the_feet_to_gather_power():
    """2027-01-01: after a turn jam the feet rest 1 s and push little by little: 3.5 s were not enough to move him."""
    lidar = {"lidar": {"type": "rplidar_c1", "x": 0.47, "y": 0.0, "yaw_deg": 0.0, "fov_deg": 360, "range_max": 12.0,
                       "range_min": 0.05, "height": 0.25, "z": 0.25, "pitch_deg": 0.0}}
    nav = Navigator(parse_nav(""), lidar)
    nav.start_forward(0.0)
    nav.turn_jams = nav.jam_rolled = 1
    nav.back = (0.0, 0.0, 0.10, 1, 0.0)
    far = [(5.0 * math.cos(a / 10), 5.0 * math.sin(a / 10)) for a in range(63)]
    d = nav.step(4.5, (0.0, 0.0, 0.0), far, {}, True)
    assert d.retrace and d.v < 0
    nav.step(6.2, (0.0, 0.0, 0.0), far, {}, True)
    assert nav.back is None                                   # and it does not go on for ever
    nav.back = (0.0, 0.0, 0.10, 1, 6.2)
    nav.step(6.4, (-0.11, 0.0, 0.0), far, {}, True)
    assert nav.back is None                                   # never more than those steps
