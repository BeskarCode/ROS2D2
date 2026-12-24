# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import math
import os

from r2_nav.follow_core import BLOCKED_AFTER, BLOCKED_REPEAT, DOME_SEARCH, Follower
from r2_nav.modes import parse_modes
from r2_nav.nav_core import parse_nav
from r2_sensors.config import load_sensors

SENSORS = load_sensors(os.path.join(os.path.dirname(__file__), "..", "..", "r2_sensors", "test", "sensors_tests.yaml"))
FLOOR = 0.28 / math.sin(math.radians(40))      # what the floor ToF reads on a flat floor
DT = 0.1


def follow_cfg(**over):
    f = parse_modes("")["follow"]
    f.update(over)
    return f


def clear_ranges(**over):
    r = {n: None for n in SENSORS if n != "lidar"}
    r["tof_floor"] = FLOOR
    r.update(over)
    return r


def marker(t, bearing=0.0, area=0.05, seen=True):
    return {"seen": seen, "bearing": bearing, "area": area, "cx": 0.5, "cy": 0.5, "t": t}


def person(dist, bearing=0.0):
    """A few lidar points on someone standing `dist` m away at `bearing`."""
    return [(dist * math.cos(bearing + a), dist * math.sin(bearing + a)) for a in (-0.03, 0.0, 0.03)]


def run(f, steps, scan=None, ranges=None, mk=lambda t: marker(t), t0=0.0):
    out = []
    for i in range(steps):
        t = t0 + i * DT
        out.append(f.step(t, mk(t), [] if scan is None else scan, clear_ranges() if ranges is None else ranges))
    return out


def follower(**over):
    return Follower(follow_cfg(**over), parse_nav(""), SENSORS)


def test_follows_straight():
    d = run(follower(), 20, scan=person(3.0))[-1]
    assert d.v > 0 and abs(d.w) < 1e-6 and d.state == "following" and d.dome == 0


def test_turns_toward_marker():
    d = run(follower(), 10, scan=person(3.0, 0.3), mk=lambda t: marker(t, bearing=0.3))[-1]
    assert d.w > 0


def test_waits_at_distance():
    f = follower(distance=1.5)
    d = run(f, 20, scan=person(1.55))[-1]
    assert d.v == 0 and d.state == "waiting"


def test_follow_never_reverses():
    out = run(follower(), 50, scan=person(0.6))
    assert out[-1].v == 0 and all(d.v >= 0 for d in out)


def test_stale_marker_is_lost():
    f = follower()
    run(f, 20, scan=person(3.0))                        # moving
    # last marker 0.4 s old and the person gone from the lidar too (else it tracks them, item 6)
    d = f.step(2.4, marker(2.0), [], clear_ranges())
    assert d.v == 0 and d.w == 0 and "lost" in d.events and d.state == "searching"
    d = f.step(2.5, marker(2.0), [], clear_ranges())
    assert "lost" not in d.events                       # once, not every step


def test_search_returns_to_front():
    f = follower(search_s=5)
    run(f, 5, scan=person(3.0))
    out = run(f, 70, scan=person(3.0), mk=lambda t: None, t0=0.5)
    searching = [d for d in out if d.state == "searching"]
    assert abs(len(searching) * DT - 5) <= 2 * DT
    assert {d.dome for d in searching} == {DOME_SEARCH, -DOME_SEARCH}
    assert isinstance(searching[0].dome, int) and searching[0].dome == DOME_SEARCH
    assert abs(sum(d.dome * DT for d in searching)) <= DOME_SEARCH * 2 * DT
    assert out[-1].state == "lost" and out[-1].dome == 0 and out[-1].v == 0
    assert sum("lost" in d.events for d in out) == 1
    d = f.step(8.0, marker(8.0), person(3.0), clear_ranges())
    assert d.state == "following" and "found" in d.events


def test_obstacle_between_stops():
    # the marker says 3 m (by its size) but something is 0.5 m ahead
    f = follower(area_ref=0.1, distance=1.5)
    out = run(f, 30, scan=person(0.5), mk=lambda t: marker(t, area=0.025))
    assert all(d.v == 0 for d in out) and out[-1].state == "blocked"


def test_size_fallback():
    f = follower(area_ref=0.1, distance=1.5)
    d = run(f, 10, scan=[], mk=lambda t: marker(t, area=0.025))[-1]   # 1.5 * sqrt(0.1 / 0.025) = 3 m
    assert d.v > 0 and d.state == "following"
    d = run(follower(), 10, scan=[], mk=lambda t: marker(t, bearing=0.2))[-1]   # no area_ref: turn only
    assert d.v == 0 and d.w > 0


def test_ramps():
    nav = parse_nav("")
    f = follower(max_speed=0.3)
    out = run(f, 40, scan=person(3.0))
    vs = [d.v for d in out]
    assert max(vs) == 0.3
    first = next(i for i, v in enumerate(vs) if v >= 0.3 - 1e-9)
    assert (first + 1) * DT >= 0.3 / nav["accel"] - 1e-6
    assert all(b - a <= nav["accel"] * DT + 1e-9 for a, b in zip([0.0] + vs, vs))


def test_blocked_repeats_sound():
    f = follower(area_ref=0.1, distance=1.5)
    out = run(f, 200, scan=[], ranges=clear_ranges(tof_front=0.1), mk=lambda t: marker(t, area=0.025))
    times = [i * DT for i, d in enumerate(out) if "blocked" in d.events]
    assert len(times) == 2
    assert abs(times[0] - BLOCKED_AFTER) <= 2 * DT and abs(times[1] - BLOCKED_AFTER - BLOCKED_REPEAT) <= 2 * DT
    assert all(d.v == 0 for d in out) and all(d.state == "blocked" for d in out)


def test_no_data():
    f = follower()
    d = f.step(0.0, marker(0.0), None, {})
    assert d.state == "no data" and d.v == 0 and d.w == 0 and d.dome == 0


def until_following(f, t0, mk, scan):
    """Steps from t0 until it moves; returns the decisions up to and including that one."""
    out = []
    for i in range(100):
        t = t0 + i * DT
        out.append(f.step(t, mk(t), scan, clear_ranges()))
        if out[-1].v > 0:
            break
    return out


def test_found_mid_search_recentres_first():
    f = follower(search_s=5)
    before = run(f, 5, scan=person(3.0))
    lost = run(f, 15, scan=[], mk=lambda t: None, t0=0.5)      # 1.5 s: dome well to one side (gone from the lidar too)
    assert abs(sum(d.dome * DT for d in lost)) > DOME_SEARCH * 0.5
    back = until_following(f, 2.0, lambda t: marker(t, bearing=0.3), person(3.0, 0.3))
    assert "found" in back[0].events and back[0].state == "recentring"
    recentring = back[:-1]
    assert recentring and all(d.state == "recentring" and d.v == 0 and d.w == 0 and d.dome < 0 for d in recentring)
    assert abs(sum(d.dome * DT for d in before + lost + recentring)) < 1e-6   # facing forward again
    assert back[-1].dome == 0 and back[-1].state == "following"


def test_no_data_mid_search_then_recentres():
    f = follower(search_s=5)
    run(f, 5, scan=person(3.0))
    lost = run(f, 10, scan=[], mk=lambda t: None, t0=0.5)              # gone from the lidar too: no tracking
    blind = [f.step(1.5 + i * DT, None, None, {}) for i in range(5)]
    assert all(d.state == "no data" and d.dome == 0 for d in blind)
    back = until_following(f, 2.0, lambda t: marker(t), person(3.0))
    assert back[0].state == "recentring" and all(d.v == 0 for d in back[:-1])
    assert abs(sum(d.dome * DT for d in lost + blind + back)) < 1e-6
    assert back[-1].state == "following"


def test_blocked_wiggles_the_dome():
    f = follower(area_ref=0.1, distance=1.5)
    out = run(f, 80, scan=[], ranges=clear_ranges(tof_front=0.1), mk=lambda t: marker(t, area=0.025))
    i = next(i for i, d in enumerate(out) if "blocked" in d.events)
    moving = [d.dome for d in out if d.dome]
    assert out[i].dome == DOME_SEARCH and set(moving) == {DOME_SEARCH, -DOME_SEARCH}
    assert abs(len(moving) * DT - 2.0) <= 2 * DT                       # about 2 s, right after the event
    assert all(d.dome == 0 for d in out[:i])
    assert abs(sum(d.dome * DT for d in out)) < 1e-6
    assert all(d.v == 0 and d.state == "blocked" for d in out)


def test_grace_after_start_no_lost_until_expired():
    from r2_nav.follow_core import GRACE
    f = Follower(follow_cfg(), parse_nav(""), SENSORS)
    f.start(0.0)
    steps = int(GRACE / DT) - 1
    out = run(f, steps, scan=[], ranges=clear_ranges(), mk=lambda t: None)
    assert all(d.events == [] and d.dome == 0 and d.v == 0 and d.w == 0 for d in out)
    out = run(f, 30, scan=[], ranges=clear_ranges(), mk=lambda t: None, t0=steps * DT)
    assert sum(d.events.count("lost") for d in out) == 1
    assert any(d.dome != 0 for d in out)


def test_grace_ends_with_first_marker():
    f = Follower(follow_cfg(), parse_nav(""), SENSORS)
    f.start(0.0)
    run(f, 3, scan=[], ranges=clear_ranges(), mk=lambda t: marker(t))
    out = run(f, 5, scan=[], ranges=clear_ranges(), mk=lambda t: marker(t, seen=False), t0=0.3)
    assert sum(d.events.count("lost") for d in out) == 1      # a marker that says "not seen" is lost at once


def test_follower_reconfigure_with_no_sensors_in_use():
    f = follower()
    f.reconfigure(sensors={})
    assert f.sensors == {}


# ---------- item 6: losing the target, lidar tracking, navigator safety and ramps ----------
def test_detection_floor_keeps_three_frames_in_stale_and_gap():
    from r2_nav.follow_core import MIN_DETECTION_HZ, STALE
    from r2_nav.gesture_core import GAP_S
    assert STALE >= 3 / MIN_DETECTION_HZ - 1e-9 and GAP_S >= 3 / MIN_DETECTION_HZ - 1e-9


def test_a_point_inside_the_circle_beside_the_way_stops_it():      # the (0.30, 0.38) case
    f = follower(); d = f.step(0.0, marker(0.0), [(2.0, 0.0), (0.30, 0.38)], clear_ranges())
    assert d.v == 0.0


def test_tracks_the_lidar_cluster_through_a_short_dropout():
    f = follower(); f.step(0.0, marker(0.0, bearing=0.2), [(2.0, 0.4)], clear_ranges())
    d = f.step(0.5, marker(0.0, bearing=0.2), [(2.0, 0.4)], clear_ranges())      # marker stamped at 0.0: stale
    assert d.state == "tracking" and d.v > 0


def test_tracking_ends_after_track_s():
    f = follower(); f.step(0.0, marker(0.0, bearing=0.2), [(2.0, 0.4)], clear_ranges())
    assert f.step(1.2, marker(0.0, bearing=0.2), [(2.0, 0.4)], clear_ranges()).state in ("searching", "lost")


def test_cluster_that_jumps_is_not_the_person():
    from r2_nav.follow_core import track_cluster
    assert track_cluster([(3.0, 0.6)], 0.2, 2.0) is None


def test_lost_turns_towards_the_last_bearing_and_sweeps_that_side_first():
    f = follower(); f.step(0.0, marker(0.0, bearing=0.5), [], clear_ranges())
    d = f.step(1.5, None, [], clear_ranges())
    assert d.w > 0 and d.dome < 0


def test_follower_uses_the_bridge_units():
    from r2_nav.bridge_units import BridgeUnits
    def top_turn(units):
        f = Follower(follow_cfg(), parse_nav("max_turn_deg: 34"), SENSORS)
        if units:
            f.units = units
        ds = run(f, 40, scan=person(3.0, 1.0), mk=lambda t: marker(t, bearing=1.0))
        return max(abs(d.w) for d in ds)
    assert top_turn(None) > 0.5 + 1e-6                   # 30 / 30 = 1 rad/s: 34 deg/s (0.59) is the limit
    assert top_turn(BridgeUnits(turn_per_radps=60.0)) <= 0.5 + 1e-9


# ---------- which sensor stopped it ----------

def test_follow_names_the_floor_sensor_at_a_step():
    f = follower()
    run(f, 5, scan=person(3.0))
    d = run(f, 1, scan=person(3.0), ranges=clear_ranges(tof_floor=None), t0=0.5)[-1]
    assert d.v == 0 and d.stopped_by["sensor"] == "tof_floor" and d.stopped_by["why"] == "no floor"
    lo, hi = d.floor["tof_floor"]
    assert d.stopped_by["limits"] == [lo, hi] and lo < FLOOR < hi


def test_follow_names_the_lidar_inside_the_circle():
    d = run(follower(), 5, scan=person(3.0) + [(0.45, 0.1)])[-1]
    assert d.v == 0 and d.stopped_by["sensor"] == "lidar" and d.stopped_by["why"] == "inside the safety circle"


def test_follow_names_the_front_sensor_that_is_too_close():
    d = run(follower(), 5, scan=person(3.0), ranges=clear_ranges(tof_front=0.2))[-1]
    assert d.v == 0 and d.stopped_by["sensor"] == "tof_front" and d.stopped_by["why"] == "too close"


def test_follow_without_obstacle_has_no_stopped_by():
    assert run(follower(), 20, scan=person(3.0))[-1].stopped_by is None
    assert run(follower(distance=1.5), 20, scan=person(1.55))[-1].stopped_by is None     # waiting beside them


def test_a_step_down_is_remembered_after_turning_to_the_person():
    f = follower()
    front, left = (0.0, 0.0, 0.0), (0.0, 0.0, math.pi / 2)
    f.step(0.0, marker(0.0), person(3.0), clear_ranges(), pose=front)
    d = f.step(0.1, marker(0.1), person(3.0), clear_ranges(tof_floor=0.9), pose=front)
    assert d.v == 0 and d.stopped_by["sensor"] == "tof_floor"
    # turned 45 deg to the left: the floor sensor sees floor again, the edge is still ahead on the right
    d = f.step(0.2, marker(0.2), person(3.0), clear_ranges(), pose=(0.1, 0.0, math.pi / 4))
    assert d.v == 0 and d.stopped_by["sensor"] == "memory"
    assert f.step(0.3, marker(0.3), person(3.0), clear_ranges(), pose=left).stopped_by is None   # beside it: the way is free


def test_the_step_is_remembered_while_the_person_is_out_of_sight():
    f = follower()
    p = (0.0, 0.0, 0.0)
    f.step(0.0, marker(0.0), person(3.0), clear_ranges(), pose=p)
    f.step(5.0, None, [], clear_ranges(tof_floor=0.9), pose=p)                   # lost: it looks round
    f.step(5.1, marker(5.1), person(3.0), clear_ranges(), pose=p)
    assert len(f.edges)


def test_a_step_near_r2_is_never_forgotten_and_one_left_behind_is_after_30_s():
    """The person stands still beyond the edge: after 30 s R2 went on towards it."""
    f = follower()
    near, away = (0.0, 0.0, 0.0), (-2.0, 0.0, 0.0)
    f.step(0.0, marker(0.0), person(3.0), clear_ranges(), pose=near)
    f.step(0.1, marker(0.1), person(3.0), clear_ranges(tof_floor=0.9), pose=near)
    for t in range(1, 100, 5):
        f.step(t, marker(t), person(3.0), clear_ranges(), pose=near)
        assert len(f.edges), t
    f.step(100.0, marker(100.0), person(3.0), clear_ranges(), pose=away)
    f.step(125.0, marker(125.0), person(3.0), clear_ranges(), pose=away)
    f.step(128.0, marker(128.0), person(3.0), clear_ranges(), pose=away)
    assert not len(f.edges)


def test_without_odometry_it_works_as_before():
    for pose in (None, (math.nan, 0.0, 0.0)):
        f = follower()
        f.step(0.0, marker(0.0), person(3.0), clear_ranges(), pose=pose)
        assert f.step(0.1, marker(0.1), person(3.0), clear_ranges(tof_floor=0.9), pose=pose).v == 0
        assert f.step(0.2, marker(0.2), person(3.0), clear_ranges(), pose=pose).stopped_by is None
