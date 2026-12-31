# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The navigator driving the simulated R2 round the simulated room, without ROS (closed_loop.py):
the same checks as docker/nav_bench.sh, deterministic and in seconds."""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))
world_mod = pytest.importorskip("r2_sim.world")
pytest.importorskip("r2_shadow_bridge.protocol")
from closed_loop import come_run, drive, follow, lidar_points, sensor_world, wander_run  # noqa: E402
from r2_sensors.config import load_sensors  # noqa: E402

SENSORS = load_sensors(os.path.join(os.path.dirname(__file__), "..", "..", "r2_sensors", "test", "sensors_tests.yaml"))


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_reaches_a_goal_round_the_table(seed):
    w = world_mod.World.default()
    w.apply({"op": "remove", "id": 4})                     # the person: leave a clear way round
    trace = drive(w, SENSORS, (2.2, 1.2), seed=seed)
    assert trace[-1][1] == "arrived", trace[-1]
    assert trace[-1][0] < 60


def test_gives_up_on_a_goal_behind_the_wall():
    trace = drive(world_mod.World.default(), SENSORS, (-3.4, -1.2), seconds=200)
    assert trace[-1][1] == "gave up", trace[-1]


@pytest.mark.parametrize("goal", [(2.2, 1.2), (-3.4, -1.2), (1.6, -1.5)])
def test_never_drives_into_things(goal):
    # the room stops R2 if it drives into something: that must never be needed
    trace = drive(world_mod.World.default(), SENSORS, goal, seconds=120, seed=4)
    bumps = [row[:6] for row in trace if row[7]]
    assert bumps == []


def test_turns_are_smooth():
    # what reaches the feet never changes its turn rate faster than turn_accel_deg allows
    trace = drive(world_mod.World.default(), SENSORS, (2.2, 1.2), seconds=60, seed=2)
    limit = math.radians(20) * 0.1 + 1 / 30 + 1e-6            # one step of the ramp + one Sabertooth unit
    # ...except turning the other way on the spot, which starts from 0 at once (shaping.shape, 2026-12-31)
    jumps = [abs(b[9] - (0.0 if a[9] * b[9] < 0 else a[9])) for a, b in zip(trace, trace[1:])]
    assert max(jumps) <= limit, max(jumps)


def _follow_world(person, box=None):
    w = world_mod.World.empty()
    w.pose = [-2.6, 0.0, 0.0]
    w.apply(dict(person, op="add", kind="post", r=0.15, height=1.7, marker=True))
    if box:
        w.apply(dict(box, op="add", kind="box"))
    return w


def _area_ref(distance):
    # what the camera sees of a person at `distance`, so the size fallback agrees with the room
    w = world_mod.World.empty()
    w.apply({"op": "add", "kind": "post", "x": distance, "y": 0.0, "marker": True})
    return w.marker_view((0.0, 0.0, 0.0))["area"]


def test_closed_loop_follow():
    # the person walks 3 m away in a straight line: R2 ends 1.5 m behind, never inside the safety circle
    from r2_nav.modes import parse_modes
    from r2_nav.nav_core import parse_nav
    fcfg = parse_modes("")["follow"]
    fcfg["area_ref"] = _area_ref(fcfg["distance"])
    w = _follow_world({"x": -0.8, "y": 0.0})
    trace = follow(w, SENSORS, lambda t: (min(-0.8 + 0.15 * t, 2.2), 0.0), seconds=45, fcfg=fcfg)
    assert abs(trace[-1][4] - 1.5) <= 0.3, trace[-1]
    assert trace[-1][3] == pytest.approx(0.0, abs=0.3)
    assert min(row[4] for row in trace) >= parse_nav("")["safety_radius"]
    assert not any(row[5] for row in trace)


def test_closed_loop_follow_stops_behind_a_box():
    # the person steps behind a tall box: R2 loses it and stops
    box = {"x": -0.5, "y": 0.0, "w": 0.6, "h": 0.6, "height": 1.3}
    w = _follow_world({"x": 1.0, "y": -1.3}, box)
    trace = follow(w, SENSORS, lambda t: (1.0, -1.3) if t < 1.5 else (1.0, 0.0), seconds=20)
    assert trace[-1][6] == 0.0 and trace[-1][1] in ("searching", "lost"), trace[-1]
    assert not any(row[5] for row in trace)
    assert math.hypot(trace[-1][2] + 2.6, trace[-1][3]) < 0.8      # it did not go looking for it


@pytest.mark.parametrize("seed", [1, 2])
def test_forward_goes_down_the_corridor_through_the_door(seed):
    w = world_mod.World.preset("corridor")
    w.apply({"op": "remove", "id": 5})                     # just the walls and the door
    x0 = w.pose[0]
    trace = drive(w, SENSORS, None, seconds=90, seed=seed)       # slow between walls (side slow-down)
    assert not any(t[7] for t in trace), [t for t in trace if t[7]][:3]     # never bumps
    assert max(t[3] for t in trace) > x0 + 4.0, trace[-1]                   # well past the door at x = 0


def test_forward_boxed_in_searches_slowly_and_gives_up():
    w = world_mod.World.empty()
    w.room = (-0.75, 0.75, -0.75, 0.75)                    # a cupboard: no way out
    w.pose = [0.0, 0.0, 0.0]
    trace = drive(w, SENSORS, None, seconds=200)
    assert trace[-1][1] == "gave up", trace[-1]
    assert any(t[1] == "searching" for t in trace)
    assert not any(t[7] for t in trace)


# ---------- Patrol and Free roam: the head (wander_core) and the legs (the navigator) together ----------
def _room():
    # the default room without its low box (the low box has its own tests below, with the obstacle memory)
    w = world_mod.World.default()
    w.apply({"op": "remove", "id": 5})
    return w


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_patrol_stays_near_its_radius(seed):
    trace = wander_run(_room(), SENSORS, "patrol", seconds=180, seed=seed)
    radius = 2.0
    assert max(row[4] for row in trace) < radius + 1.0, max(row[4] for row in trace)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_free_roam_never_touches(seed):
    trace = wander_run(_room(), SENSORS, "free", seconds=180, seed=seed)
    assert not any(row[5] for row in trace), next(r for r in trace if r[5])


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_free_roam_keeps_moving(seed):
    trace = wander_run(_room(), SENSORS, "free", seconds=180, seed=seed)
    walked = sum(math.hypot(b[2] - a[2], b[3] - a[3]) for a, b in zip(trace, trace[1:]))
    assert walked > 3.0, walked


@pytest.mark.parametrize("mode", ["patrol", "free"])
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_wander_with_the_low_box_never_touches(mode, seed):
    # the low box: only the sonars and ToF see it, and only ahead. The obstacle memory keeps it beside R2
    rows = wander_run(world_mod.World.default(), SENSORS, mode, seconds=180, seed=seed)
    assert not any(r[5] for r in rows), next(r for r in rows if r[5])


def test_free_roam_covers_at_least_as_much_with_the_lidar():
    def cells(rows):
        return len({(round(r[2] / 0.5), round(r[3] / 0.5)) for r in rows})
    with_open = sum(cells(wander_run(_room(), SENSORS, "free", seed=s)) for s in (1, 2, 3))
    without = sum(cells(wander_run(_room(), SENSORS, "free", seed=s, use_open=False)) for s in (1, 2, 3))
    assert with_open >= without, (with_open, without)


def test_come_from_the_side():
    # a person 3 m away at 60 degrees to the right stares at R2: he turns, lines the dome up, checks with
    # the lidar and ends about 1 m from them facing them, never inside the safety circle of a wall
    from r2_nav.nav_core import parse_nav
    w = world_mod.World.empty()
    start = (-1.5, 1.2)
    w.pose = [start[0], start[1], 0.0]
    a = -math.radians(60)
    person = (start[0] + 3 * math.cos(a), start[1] + 3 * math.sin(a))
    # the camera is on the dome and sees 30 deg to each side: the dome was left looking that way
    rows = come_run(w, SENSORS, person, seconds=20, dome_deg=40)
    last = rows[-1]
    assert last[1] == "arrived", last
    # the lidar sees the person's front, so the 1 m is to their surface (the post is 0.2 m in radius)
    assert 0.85 <= last[5] - 0.2 <= 1.15, last
    assert abs(last[6]) <= 15, last
    assert not any(r[7] for r in rows)
    x0, x1, y0, y1 = w.room
    r = parse_nav("")["safety_radius"]
    assert min(min(row[2] - x0, x1 - row[2], row[3] - y0, y1 - row[3]) for row in rows) >= r


# ---------- item 10: commands-only odometry, doors, closed rooms, dead ends ----------
def _door_world(gap):
    """The corridor (1.4 m between walls) with nothing in it but a thin wall across at x = 0 with a
    door `gap` wide centred on y = 0."""
    w = world_mod.World.preset("corridor")
    for i in (3, 4, 5):
        w.apply({"op": "remove", "id": i})
    side = 0.7 - gap / 2
    for sign in (1, -1):
        w.apply({"op": "add", "kind": "box", "x": 0.0, "y": sign * (gap / 2 + side / 2), "w": 0.05, "h": side,
                 "height": 0.9})
    return w


def test_commands_odometry_matches_the_truth_without_bumps():
    w = world_mod.World.empty(); w.pose = [-2.0, 0.0, 0.0]
    trace = drive(w, SENSORS, (1.0, 0.0), odom="commands", seconds=40)
    assert trace[-1][1] == "arrived" and math.hypot(w.pose[0] - 1.0, w.pose[1]) < 0.35


# The circle (safety_radius 0.55) stops R2 for anything nearer than 0.52 m in the whole front half
# (safety_cone_deg 90, since the wall it hit on 2026-12-19), so a door needs about 1.1 m.
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_forward_through_a_1_1_m_door(seed):
    trace = drive(_door_world(1.1), SENSORS, None, seconds=90, seed=seed)
    assert not any(t[7] for t in trace) and max(t[3] for t in trace) > 1.0


@pytest.mark.parametrize("gap", [0.9, 1.0])
def test_forward_stops_before_a_door_narrower_than_the_circle(gap):
    trace = drive(_door_world(gap), SENSORS, None, seconds=90)
    assert not any(t[7] for t in trace)
    assert -1.5 < max(t[3] for t in trace) < -0.4          # it got near the door (x = 0) and never went in


@pytest.mark.parametrize("mode", ["patrol", "free"])
def test_wander_in_a_closed_room_ends_stopped(mode):
    w = world_mod.World.empty(); w.room = (-0.75, 0.75, -0.75, 0.75); w.pose = [0.0, 0.0, 0.0]
    rows = wander_run(w, SENSORS, mode, seconds=300)
    assert all(r[6] == 0.0 for r in rows[-100:]) and rows[-1][1] == "gave up"
    assert not any(r[5] for r in rows)


def test_patrol_dead_end_turns_back_and_keeps_going():
    # the corridor closed 1.9 m ahead: between walls 1.4 m apart Patrol goes slowly (about 1.5 cm/s on
    # average, much of it searching), so a dead end further away is not reached in 3 minutes
    w = world_mod.World.preset("corridor"); w.apply({"op": "remove", "id": 5})
    w.apply({"op": "add", "kind": "box", "x": -1.5, "y": 0.0, "w": 0.05, "h": 1.4, "height": 0.9})
    rows = wander_run(w, SENSORS, "patrol", seconds=180)
    assert not any(r[5] for r in rows)
    xs = [r[2] for r in rows]
    far = next(i for i, x in enumerate(xs) if x > max(xs) - 0.1)   # the first time it got to the end
    assert max(xs) > -2.5                                  # it got to the dead end
    assert min(xs[far:]) < max(xs) - 0.6                   # and came back along the corridor


def test_forward_commands_only_notices_an_invisible_push():
    w = world_mod.World.empty(); w.pose = [1.0, 0.0, 0.0]
    assert w.apply({"op": "add", "kind": "box", "x": 1.6, "y": 0.0, "w": 0.2, "h": 1.0, "height": 0.9}) is None
    box = w.obstacles[-1]["id"]                                   # the id apply() assigned
    lidar = next(s for s in SENSORS.values() if s["type"] == "rplidar_c1")
    ahead = lambda pts: [p for p in pts if 0.0 < p[0] < 0.8 and abs(p[1]) < 0.5]   # noqa: E731
    seen = sensor_world(w, (box,))
    assert ahead(lidar_points(world_mod.SensorSim(1), w, tuple(w.pose), lidar))      # the box is really there
    assert not ahead(lidar_points(world_mod.SensorSim(1), seen, tuple(w.pose), lidar))   # and the sensors miss it
    front = [s for s in SENSORS.values() if s["type"] != "rplidar_c1" and s.get("pitch_deg", 0) <= 30]
    near = lambda world: [r for r in (world_mod.SensorSim(1).range_of(world, tuple(w.pose), s) for s in front)   # noqa: E731
                          if r is not None and r < 1.0]
    assert near(w) and not near(seen)                             # the wall 2 m ahead may echo; the box must not
    trace = drive(w, SENSORS, None, seconds=30, odom="commands", invisible=(box,),
                  nav_setup=lambda n: setattr(n, "odom_quality", "commands_only"))
    assert any(t[7] for t in trace)                               # it did push something it cannot see
    first = next(t for t in trace if t[1] in ("searching", "reversing"))
    assert first[0] < 8.0
    # each push is cut by the lidar's progress check (3 s window); then it backs up and turns away,
    # the second time to the same side: at most two pushes, never one that goes on
    pushes, run_ = [], 0
    for t in trace:
        if t[7]:
            run_ += 1
        elif run_:
            pushes.append(run_); run_ = 0
    pushes += [run_] if run_ else []
    assert len(pushes) <= 2 and max(pushes) < 35, pushes


# m: one floor sensor looks at one spot ahead of the centre, so along an edge R2 can come closer than its
# 0.30 m footprint; without the drop memory its centre got to 0.03 m from the edge (2026-12-24)
EDGE_ROOM = 0.20


@pytest.mark.parametrize("heading", [0, 20, 45])
@pytest.mark.parametrize("seed", [1, 2])
def test_forward_keeps_away_from_a_step_down(heading, seed):
    w = world_mod.World.preset("step")
    edge = w.drops[0][0]
    w.pose = [-1.5, -1.0 if heading else 0.0, math.radians(heading)]
    trace = drive(w, SENSORS, None, seconds=90, seed=seed)
    assert max(r[3] for r in trace) > edge - 0.9                   # it did get to it
    assert max(r[3] for r in trace) < edge - EDGE_ROOM, max(trace, key=lambda r: r[3])


@pytest.mark.parametrize("seed", [1, 2])
def test_follow_keeps_away_from_a_step_down_it_has_seen(seed):
    """The person walks beyond the edge: R2 stops at it, turns after them and must not go over it from the
    side (its centre got to 0.11 m from the edge before Follow remembered it)."""
    w = world_mod.World.preset("step")
    edge = w.drops[0][0]
    w.pose = [-0.6, -1.0, 0.0]
    w.apply({"op": "add", "kind": "post", "x": 2.6, "y": -1.0, "r": 0.15, "height": 1.7, "marker": True})

    def person(t):                                       # still 6 s, then to (1.3, 1.8) at 0.25 m/s
        k = min(1.0, max(0.0, t - 6) * 0.25 / math.hypot(1.3, 2.8))
        return 2.6 - 1.3 * k, -1.0 + 2.8 * k
    trace = follow(w, SENSORS, person, seconds=60, seed=seed)
    assert max(r[2] for r in trace) > edge - 0.9                   # it did get to it
    assert max(r[2] for r in trace) < edge - EDGE_ROOM, max(trace, key=lambda r: r[2])


def test_follow_leaves_a_step_behind_when_the_person_comes_back():
    """Remembering the edge must not hold R2 there once the person is on its own side."""
    w = world_mod.World.preset("step")
    w.pose = [-0.6, -1.0, 0.0]
    w.apply({"op": "add", "kind": "post", "x": 2.6, "y": -1.0, "r": 0.15, "height": 1.7, "marker": True})
    way = [(2.6, -1.0), (1.8, 0.6), (-0.4, 1.0), (-1.6, 1.4)]

    def person(t):
        d = max(0.0, t - 10) * 0.2
        for (x0, y0), (x1, y1) in zip(way, way[1:]):
            n = math.hypot(x1 - x0, y1 - y0)
            if d <= n:
                return x0 + (x1 - x0) * d / n, y0 + (y1 - y0) * d / n
            d -= n
        return way[-1]
    trace = follow(w, SENSORS, person, seconds=60)
    assert max(r[2] for r in trace) < w.drops[0][0] - EDGE_ROOM
    assert trace[-1][2] < 0.1 and trace[-1][3] > -0.3, trace[-1]    # it went after them, away from the edge
