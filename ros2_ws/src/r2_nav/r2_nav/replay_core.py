# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""A recorded run fed again through the navigator's logic (nav_core), without ROS: "what would R2
have decided with other settings?". tools/replay_run.py reads the bag on a PC and calls this.

The messages are (topic, time s, dict) as run_summary takes them. They go into the same pieces the
navigator node uses, in its order (SensorInputs, LidarGate, Navigator.step, shape), and at every
/nav/state the droid published (one per tick) the decision is made again and set beside the
recorded one. R2 does not move differently in a replay: once the decisions part, the recorded
sensors no longer show what the new settings would have seen, so `differences` says from when the
comparison stops being reliable.

Replayed: Go to a point (odom goals), Go forward, and Patrol / Free roam with the wander node's
course (/wander/heading, /wander/hold). Not replayed: the map planner's goals and Nav2 (their own
nodes decide there)."""
import json
import math

from r2_nav.lidar_gate import LidarGate, motor_policy
from r2_nav.modes import WANDER_MODES, nav_mode
from r2_nav.nav_core import Navigator, brake_speed, course_fresh, is_lidar
from r2_nav.shaping import SensorInputs, lidar_pose, shape

ODOM_STALE = 0.5        # = navigator_node
COURSE_STALE = 2.0
QUALITY_STALE = 2.0


class _Msg:
    """A dict seen as a message (SensorInputs reads m.ranges, m.angle_min...)."""

    def __init__(self, d):
        self.__dict__.update(d)


def _yaw(q):
    return math.atan2(2 * (q.get("w", 1) * q.get("z", 0) + q.get("x", 0) * q.get("y", 0)),
                      1 - 2 * (q.get("y", 0) ** 2 + q.get("z", 0) ** 2))


def _num(v, default=0.0):
    return v if isinstance(v, (int, float)) and math.isfinite(v) else default


def _odom_pose(d):
    p = ((d.get("pose") or {}).get("pose") or {})
    pos, q = p.get("position") or {}, p.get("orientation") or {}
    return (_num(pos.get("x")), _num(pos.get("y")), _yaw(q))


def replay(msgs, cfg, sensors, period=0.1, hw=None):
    """[{"t", "rec_state", "rec_v", "rec_w", "new_state", "new_v", "new_w", "why"}] one per recorded
    navigator tick (t: seconds from the first message).

    The bag starts a few ms after the mode: the navigator may tick before the bag's first /odom or
    /wander/heading, which the droid already had from before. Then the bag's first one stands in."""
    msgs = list(msgs)
    first_odom = next((m for m in msgs if m[0] == "/odom"), None)
    first_course = next((m for m in msgs if m[0] == "/wander/heading"
                         and isinstance(m[2].get("data"), (int, float)) and math.isfinite(m[2]["data"])), None)
    nav = Navigator(cfg, {n: s for n, s in sensors.items() if s.get("enabled", True)}, hw)
    lidar = next((s for s in sensors.values() if is_lidar(s)), None)
    lidar_name = next((n for n, s in sensors.items() if is_lidar(s)), None)
    gate = LidarGate(motor_policy(sensors))
    inputs = SensorInputs()
    mode, auto_on, running = "", False, None
    pose, odom_t, seen_v = None, None, 0.0
    course, hold, quality = None, False, None
    out, last, first = (0.0, 0.0), None, None
    rows = []
    first_sensor, seen = {}, set()
    for m in msgs:
        if (m[0] == "/scan" or m[0].startswith("/range/")) and m[0] not in first_sensor:
            first_sensor[m[0]] = m

    def feed(topic, now, d):
        """A sensor message into the inputs, as the navigator node takes it."""
        seen.add(topic)
        if topic == "/scan":
            if lidar is not None and lidar.get("enabled", True):
                inputs.on_scan_msg(now, _Msg(d), lidar_pose(lidar))
                gate.on_scan(now)
            return
        name = topic[len("/range/"):]
        if name in sensors and sensors[name].get("enabled", True):
            r = d.get("range")
            inputs.on_range(name, now, r if isinstance(r, (int, float)) and math.isfinite(r) else None,
                            cfg["filter"])

    for topic, now, d in msgs:
        first = now if first is None else first
        if topic == "/r2/mode":
            mode = d.get("data") or ""
        elif topic == "/r2/auto_mode":
            auto_on = bool(d.get("data"))
        elif topic == "/odom":
            pose = _odom_pose(d)
            seen_v = _num((((d.get("twist") or {}).get("twist") or {}).get("linear") or {}).get("x"))
            odom_t = now
        elif topic == "/scan" or topic.startswith("/range/"):
            feed(topic, now, d)
        elif topic == "/nav/goal":
            pos = ((d.get("pose") or {}).get("position") or {})
            if (d.get("header") or {}).get("frame_id") != "map":
                nav.set_odom_goal(_num(pos.get("x")), _num(pos.get("y")), goto=nav_mode(mode) == "goto")
        elif topic == "/nav/cancel":
            nav.cancel_by_user()
        elif topic == "/wander/heading":
            v = d.get("data")
            if isinstance(v, (int, float)) and math.isfinite(v):
                course = (now, v)
        elif topic == "/wander/hold":
            hold = bool(d.get("data"))
        elif topic == "/odom/quality":
            try:
                q = json.loads(d.get("data") or "")
            except ValueError:
                q = None
            if isinstance(q, dict):
                quality = (now, q)
        elif topic == "/nav/state":
            try:
                rec = json.loads(d.get("data") or "")
            except ValueError:
                continue
            mine = nav_mode(mode)
            if mine is None:
                running, last = None, None
                gate.update(now, False)
                continue
            if not rows:
                for t2, m in first_sensor.items():
                    if t2 not in seen and m[1] - now < inputs.stale:
                        feed(t2, now, m[2])                         # the bag's first, see above
            if pose is None and first_odom is not None and first_odom[1] - now < ODOM_STALE:
                pose, odom_t = _odom_pose(first_odom[2]), now          # the bag's first, see above
            dt = period if last is None else max(0.01, min(0.5, now - last))
            last = now
            auto = auto_on
            if (mine, auto) != running:                    # = navigator_node._mode_changed
                before, running = running, (mine, auto)
                nav.on_mode_change()
                nav.clear_request()
                nav.wandering = mine in WANDER_MODES
                if before is not None and before[0] in ("forward",) + WANDER_MODES and before[1]:
                    nav.cancel()
                if not auto:
                    inputs.disarm()
                else:
                    inputs.arm(now)
                    if mine == "forward" and pose is not None:
                        nav.start_forward(pose[2])
                    elif mine in WANDER_MODES:
                        course = None
                        if not rows and first_course is not None and first_course[1] - now < COURSE_STALE:
                            course = (now, first_course[2]["data"])    # the bag's first, see above
            gate.update(now, auto)
            moving = not rows and auto and bool(_num(rec.get("v")) or _num(rec.get("w")))
            if moving:
                gate.seen = True        # the bag starts with R2 already moving: the lidar was spinning
            if auto and not gate.ready(now):
                auto = False
            if mine in WANDER_MODES and auto:
                if course_fresh(course, now, COURSE_STALE):
                    nav.steer(course[1], hold)
                else:
                    nav.cancel()
            q = quality[1] if quality and now - quality[0] <= QUALITY_STALE else {}
            nav.odom_quality, nav.slip = q.get("quality"), bool(q.get("slip", False))
            odom_ok = odom_t is not None and now - odom_t < ODOM_STALE
            snap = inputs.snapshot(now, lidar_name, pose if odom_ok else None)
            dec = nav.step(now, pose if odom_ok else None, snap.scan_xy, snap.ranges, auto,
                           speed=brake_speed(out[0], seen_v), lost=snap.lost)
            out = (0.0, 0.0) if not auto else shape(out, dec.v, dec.w, dec.hard_stop, cfg, dt, dec.no_turn, dec.turn_quick)
            if moving:
                # ...after a switch from another mode: carry on from the speed it had, not from a standstill
                out = (_num(rec.get("v")), _num(rec.get("w")))
            rows.append({"t": round(now - first, 3), "rec_state": rec.get("state", ""),
                         "rec_v": _num(rec.get("v")), "rec_w": _num(rec.get("w")),
                         # (v, w) after the node's ramps, as /nav/state carries them
                         "new_state": dec.state, "new_v": round(out[0], 3), "new_w": round(out[1], 3),
                         "why": dec.why})
    return rows


def differences(rows, dv=0.05, dw=0.1):
    """{"diverged_at": t of the first difference or None, "spans": [{"start", "end", "what"}]}: the
    stretches where the state changes or |Δv| > dv or |Δw| > dw. After diverged_at the recording no
    longer shows what R2 would have met: read the rest as a hint, not a verdict."""
    spans, cur = [], None
    for r in rows:
        what = []
        if r["new_state"] != r["rec_state"]:
            what.append(f"state {r['rec_state']} -> {r['new_state']}")
        if abs(r["new_v"] - r["rec_v"]) > dv:
            what.append("v")
        if abs(r["new_w"] - r["rec_w"]) > dw:
            what.append("w")
        if what:
            if cur is None:
                cur = {"start": r["t"], "end": r["t"], "what": []}
                spans.append(cur)
            cur["end"] = r["t"]
            for w in what:
                if w not in cur["what"]:
                    cur["what"].append(w)
        else:
            cur = None
    for s in spans:
        s["what"] = ", ".join(s["what"])
    return {"diverged_at": spans[0]["start"] if spans else None, "spans": spans}
