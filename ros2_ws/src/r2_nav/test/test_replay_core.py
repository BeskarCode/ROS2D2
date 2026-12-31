# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""replay_core: a recorded run fed again through nav_core, with the same or other settings."""
import json
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))
world_mod = pytest.importorskip("r2_sim.world")
pytest.importorskip("r2_shadow_bridge.protocol")
from closed_loop import DRIVE, MAX_ANG, MAX_LIN, TURN  # noqa: E402
from r2_nav.lidar_gate import LidarGate, motor_policy  # noqa: E402
from r2_nav.nav_core import Navigator, parse_nav  # noqa: E402
from r2_nav.replay_core import differences, replay  # noqa: E402
from r2_nav.shaping import SensorInputs, lidar_pose, shape  # noqa: E402
from r2_sensors.config import load_sensors  # noqa: E402
from r2_shadow_bridge.protocol import twist_to_units, units_to_twist  # noqa: E402

SENSORS = load_sensors(os.path.join(os.path.dirname(__file__), "..", "..", "r2_sensors", "test", "sensors_tests.yaml"))
T0 = 1_798_100_000.0


class _Scan:
    def __init__(self, d):
        self.__dict__.update(d)


def record_forward(cfg, seconds=25.0, dt=0.1):
    """What the droid's bag would hold for Go forward down a corridor towards a box: the navigator
    node's own sequence (inputs, lidar gate, step, shape) and the messages it reads and writes."""
    w = world_mod.World.preset("corridor")
    w.apply({"op": "add", "kind": "box", "x": 1.6, "y": 0.0, "w": 0.3, "h": 0.6, "height": 0.9})
    w.pose = [0.0, 0.0, 0.0]
    sim = world_mod.SensorSim(1)
    lidar = next(s for s in SENSORS.values() if s["type"] == "rplidar_c1")
    nav = Navigator(cfg, SENSORS)
    gate = LidarGate(motor_policy(SENSORS))
    inputs = SensorInputs()
    msgs = [("/r2/mode", T0, {"data": "forward"}), ("/r2/auto_mode", T0, {"data": True})]
    out, t, started = (0.0, 0.0), 0.0, False
    while t < seconds:
        now = T0 + t
        x, y, th = w.pose
        odom = {"pose": {"pose": {"position": {"x": x, "y": y, "z": 0.0},
                                  "orientation": {"x": 0.0, "y": 0.0, "z": math.sin(th / 2), "w": math.cos(th / 2)}}},
                "twist": {"twist": {"linear": {"x": out[0]}, "angular": {"z": out[1]}}}}
        msgs.append(("/odom", now, odom))
        a0, inc, rs = sim.scan(w, (x, y, th), lidar, 1.0)
        scan = {"ranges": list(rs), "angle_min": a0, "angle_increment": inc, "range_min": 0.05, "range_max": 12.0}
        msgs.append(("/scan", now, scan))
        inputs.on_scan_msg(now, _Scan(scan), lidar_pose(lidar))
        gate.on_scan(now)
        for n, s in SENSORS.items():
            if s["type"] != "rplidar_c1":
                r = sim.range_of(w, (x, y, th), s)
                msgs.append((f"/range/{n}", now, {"range": r if r is not None else float("inf")}))
                inputs.on_range(n, now, r, cfg["filter"])
        if not started:
            nav.on_mode_change()
            inputs.arm(now)
            nav.start_forward(th)
            started = True
        gate.update(now, True)
        auto = gate.ready(now)
        snap = inputs.snapshot(now)
        d = nav.step(now, (x, y, th), snap.scan_xy, snap.ranges, auto, speed=out[0], lost=snap.lost)
        out = (0.0, 0.0) if not auto else shape(out, d.v, d.w, d.hard_stop, cfg, dt, d.no_turn, d.turn_quick)
        # = navigator_node: /nav/state carries the shaped (v, w), what went to the feet
        msgs.append(("/nav/state", now, {"data": json.dumps({"state": d.state, "why": d.why, "v": round(out[0], 3),
                                                             "w": round(out[1], 3)})}))
        du, tu = twist_to_units(out[0], out[1], DRIVE, TURN, MAX_LIN, MAX_ANG)
        v, wz = units_to_twist(du, tu, DRIVE, TURN)
        w.pose = list(world_mod.step_pose(w.pose, v, wz, dt))
        t = round(t + dt, 3)
    msgs.append(("/r2/mode", T0 + seconds, {"data": ""}))
    return msgs


def test_replay_with_the_same_settings_matches_the_recording():
    cfg = parse_nav("")
    rows = replay(record_forward(cfg), cfg, SENSORS)
    assert len(rows) > 200
    assert all(r["new_state"] == r["rec_state"] for r in rows)
    assert max(abs(r["new_v"] - r["rec_v"]) for r in rows) < 1e-3
    assert differences(rows)["diverged_at"] is None
    first = rows[0]
    assert first["new_v"] < 0.05                       # the start ramp, as the node publishes it (0.025 / tick)


def test_a_bigger_safety_radius_stops_earlier():
    cfg = parse_nav("")
    msgs = record_forward(cfg)
    bigger = parse_nav("safety_radius: 0.75\n")
    rows = replay(msgs, bigger, SENSORS)
    rec_stop = next(r["t"] for r in rows if r["rec_state"] != "forward" and r["t"] > 1.0)
    new_stop = next(r["t"] for r in rows if r["new_state"] != "forward" and r["t"] > 1.0)
    assert new_stop < rec_stop
    assert differences(rows)["diverged_at"] <= new_stop


def test_differences_reports_the_first_divergence():
    rows = [{"t": 0.1 * i, "rec_state": "forward", "new_state": "forward", "rec_v": 0.2, "new_v": 0.2,
             "rec_w": 0.0, "new_w": 0.0} for i in range(10)]
    for r in rows[4:7]:
        r["new_state"], r["new_v"] = "waiting", 0.0
    rows[8]["new_w"] = 0.5
    out = differences(rows)
    assert out["diverged_at"] == pytest.approx(0.4)
    spans = out["spans"]
    assert spans[0]["start"] == pytest.approx(0.4) and spans[0]["end"] == pytest.approx(0.6)
    assert "state forward -> waiting" in spans[0]["what"] and "v" in spans[0]["what"]
    assert spans[1]["start"] == pytest.approx(0.8) and "w" in spans[1]["what"]


def test_no_nav_state_gives_nothing_to_compare():
    assert replay([("/r2/mode", T0, {"data": "follow"})], parse_nav(""), SENSORS) == []
    assert differences([]) == {"diverged_at": None, "spans": []}


def test_a_run_that_starts_moving_replays_from_that_speed():
    """After a switch (Forward -> Patrol) the new bag starts with R2 already moving: the replay starts
    from the recorded speed, the lidar already spinning, not from a standstill."""
    cfg = parse_nav("")
    msgs = record_forward(cfg)
    cut = T0 + 3.0
    tail = [("/r2/mode", cut, {"data": "forward"}), ("/r2/auto_mode", cut, {"data": True})]
    tail += [m for m in msgs if m[1] > cut and m[0] not in ("/r2/mode", "/r2/auto_mode")]
    rows = replay(tail, cfg, SENSORS)
    assert rows[0]["rec_v"] > 0.1
    assert abs(rows[0]["new_v"] - rows[0]["rec_v"]) < 0.05
    assert rows[0]["new_state"] == rows[0]["rec_state"]


def test_a_bag_whose_first_tick_comes_before_the_first_odom_and_scan():
    """The bag starts a few ms after the mode: the navigator's first tick may come before the first
    /odom in it (the droid had one from before). The replay takes the bag's first /odom then."""
    cfg = parse_nav("")
    late = ("/odom", "/scan") + tuple(f"/range/{n}" for n in SENSORS)
    msgs = [m for m in record_forward(cfg) if not (m[0] in late and m[1] < T0 + 0.05)]
    rows = replay(msgs, cfg, SENSORS)
    assert rows[0]["new_state"] == "forward"
    assert differences(rows)["diverged_at"] is None
