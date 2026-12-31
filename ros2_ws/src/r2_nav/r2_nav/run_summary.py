# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""A recorded automatic run -> the summary the web console shows (Setup -> Runs), without ROS.

The messages come already read from the bag as (topic, time s, dict): run_recorder_node reads them
on the Pi with rosbag2_py, tools/replay_run.py on a PC with the mcap library, and both turn each
message into plain dicts with msg_to_dict(). The summary has
  header  what ran, when, for how long, how it ended, how far R2 went
  series  5 samples a second of what the console draws (the newest value at each instant), with
          R2's pose (x, y, yaw from /odom) and the navigator's why in force
  events  what happened, in order: the navigation's states (each with the speed and turn it chose
          and what the sensors measured then: stops, filtered, raw; which sensor stopped R2:
          stopped_by; the floor sensors' limits: floor), stops, loop warnings, what
          went to the Mega and its AUTO/ERR/TRACK lines, and the end
  scan    the lidar for the top view, sampled (see _ScanSampler); absent when the run had none
Nothing in it is NaN or infinite (None instead), so json.dumps(..., allow_nan=False) works.
"""
import array
import json
import math

RATE_HZ = 5
STEP = 1.0 / RATE_HZ
FRONT_DEG = 30                       # front_m: the lidar's nearest point within +-30 deg ahead
STOP_STATES = ("waiting", "stuck", "gave up", "sensor lost", "no data", "stop", "localization lost")
STATE_TOPICS = ("/nav/state", "/follow/state", "/come/state")
MEGA_PREFIXES = ("AUTO", "ERR", "TRACK")
SCAN_EVERY_S = 1.0                   # the lidar kept in the summary: one scan a second...
SCAN_BEAM_STEP = 4                   # ...one beam in four...
SCAN_MAX = 1200                      # ...and at most this many (a longer run keeps them sparser)
LOOP_KEYS = {"v_want": "want", "v_seen": "seen", "w_want": "w_want", "drive": "drive", "turn": "turn"}


def msg_to_dict(m):
    """A ROS message object (rclpy's, rosbag2_py's or mcap_ros2's) -> plain dicts and lists."""
    if isinstance(m, (str, bytes, bool, int, float)) or m is None:
        return m
    if isinstance(m, (list, tuple, array.array)):
        return [msg_to_dict(v) for v in m]
    if hasattr(m, "tolist"):                                   # numpy arrays
        return m.tolist()
    if hasattr(m, "get_fields_and_field_types"):
        names = list(m.get_fields_and_field_types())
    elif hasattr(m, "__slots__"):
        names = [n.lstrip("_") for n in m.__slots__]
    else:
        names = list(vars(m))
    return {n: msg_to_dict(getattr(m, n)) for n in names}


def _num(v):
    """A finite float, or None."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None
    return v


def _r(v, nd=3):
    v = _num(v)
    return None if v is None else round(v, nd)


def _band(v):
    """[low, high] rounded, or None when it is not that."""
    if not isinstance(v, list) or len(v) != 2 or _num(v[0]) is None or _num(v[1]) is None:
        return None
    return [_r(v[0]), _r(v[1])]


def _bands(v):
    """{floor sensor: [low, high]}: the readings it took as floor."""
    return {str(k): b for k, x in v.items() if (b := _band(x))} if isinstance(v, dict) else {}


def _stopped_by(v):
    """nav_core.stop_cause()'s dict, checked, or None."""
    if not isinstance(v, dict) or not isinstance(v.get("sensor"), str):
        return None
    return {"sensor": v["sensor"], "why": str(v.get("why") or ""), "reading": _r(v.get("reading")),
            "limits": _band(v.get("limits")) or _r(v.get("limits"))}


def _json(d):
    try:
        out = json.loads(d.get("data", ""))
    except (TypeError, ValueError):
        return {}
    return out if isinstance(out, dict) else {}


def _readings(v):
    """A dict of sensor -> metres (None when not a finite number); anything else -> {}."""
    return {str(k): _r(x) for k, x in v.items()} if isinstance(v, dict) else {}


def _yaw(q):
    """Yaw (rad) of a quaternion dict, or None."""
    x, y, z, w = (_num((q or {}).get(k)) for k in ("x", "y", "z", "w"))
    if None in (x, y, z, w):
        return None
    return math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def _front(scan, lidar_yaw=0.0):
    """The nearest lidar point within +-FRONT_DEG of R2's front, or None. lidar_yaw: how the lidar is turned on R2."""
    rs, a0, inc = scan.get("ranges") or [], scan.get("angle_min"), scan.get("angle_increment")
    if a0 is None or not inc:
        return None
    a0 += lidar_yaw
    lim = math.radians(FRONT_DEG)
    best = None
    for i, r in enumerate(rs):
        a = math.atan2(math.sin(a0 + i * inc), math.cos(a0 + i * inc))
        r = _num(r)
        if r is not None and r > 0 and abs(a) <= lim + 1e-9 and (best is None or r < best):
            best = r
    return best


class _Track:
    """One series: (t, value) changes, sampled later on the 5 Hz grid."""

    def __init__(self):
        self.points = []

    def put(self, t, v):
        self.points.append((t, v))

    def sample(self, grid):
        out, i, cur = [], 0, None
        for g in grid:
            while i < len(self.points) and self.points[i][0] <= g + 1e-9:
                cur = self.points[i][1]
                i += 1
            out.append(cur)
        return out


class _ScanSampler:
    """The lidar for the top view: a scan every `every` s, 1 beam in SCAN_BEAM_STEP, cm.
    When SCAN_MAX are kept, every other one goes and the spacing doubles."""

    def __init__(self):
        self.t, self.a0, self.step, self.ranges = [], [], [], []
        self.every, self.last = SCAN_EVERY_S, None

    def put(self, t, scan):
        a0, inc = _num(scan.get("angle_min")), _num(scan.get("angle_increment"))
        if a0 is None or not inc or (self.last is not None and t < self.last + self.every - 1e-6):
            return
        self.last = t
        self.t.append(t)
        self.a0.append(round(a0, 5))
        self.step.append(round(inc * SCAN_BEAM_STEP, 6))
        self.ranges.append([_r(r, 2) for r in (scan.get("ranges") or [])[::SCAN_BEAM_STEP]])
        if len(self.t) >= SCAN_MAX:
            for lst in (self.t, self.a0, self.step, self.ranges):
                del lst[1::2]
            self.every *= 2
            self.last = self.t[-1]                # the one just added may have gone: count from the last kept

    def out(self):
        if not self.t:
            return None
        return {"t": self.t, "angle_min": self.a0, "angle_step": self.step, "ranges": self.ranges}


def summarize(msgs, meta):
    """msgs: iterable of (topic, t, dict) in the bag's order. meta: what the recorder knows
    (mode, version, host, sim, recorder_error, end_reason, lidar: {x, y, yaw} on R2...), copied over the header."""
    tracks = {k: _Track() for k in ("v_want", "v_seen", "w_want", "w_gyro", "drive", "turn",
                                    "front_m", "odom_quality", "nav_state",
                                    "x", "y", "yaw", "why")}
    ranges, events, scans = {}, [], _ScanSampler()
    lidar_yaw = _num((meta.get("lidar") or {}).get("yaw")) or 0.0
    first, rel_prev = None, 0.0
    mode, reason, last_why, nav_prev, loop_prev = "", None, "", None, ""
    dist, max_v, last_xy = 0.0, 0.0, None

    for topic, stamp, d in msgs:
        if first is None:
            first = stamp
        t = round(max(rel_prev, stamp - first), 3)          # a clock jump back never goes back in t
        rel_prev = t
        if topic == "/r2/mode":
            if d.get("data") and not mode:
                mode = d["data"]
        elif topic == "/r2/auto_mode/reason":
            reason = d.get("data") or reason
        elif topic in STATE_TOPICS:                      # one at a time: the navigator is silent in the others' modes
            st = _json(d)
            state, why = st.get("state", ""), st.get("why", "")
            tracks["nav_state"].put(t, state)
            tracks["why"].put(t, why or None)
            last_why = why or last_why
            by = _stopped_by(st.get("stopped_by"))
            named = by and (by["sensor"], by["why"])
            if nav_prev is None or (state, why) != nav_prev[0] or (named and named != nav_prev[1]):
                nav_prev = ((state, why), named)
                # following or coming, waiting beside the person is no stop: only a sensor's is
                stopped = state in STOP_STATES if topic == "/nav/state" else by is not None
                events.append({"t": t, "kind": "stop" if stopped else "nav",
                               "text": f"{state}: {why}" if why else state,
                               "v": _r(st.get("v")), "w": _r(st.get("w")),
                               "stops": _readings(st.get("stops")), "filtered": _readings(st.get("filtered")),
                               "raw": _readings(st.get("raw")), "stopped_by": by, "floor": _bands(st.get("floor"))})
        elif topic == "/foot/loop":
            lp = _json(d)
            for key, src in LOOP_KEYS.items():
                tracks[key].put(t, _r(lp.get(src)))
            warning = lp.get("warning") or ""
            if warning and warning != loop_prev:
                events.append({"t": t, "kind": "loop", "text": warning})
            loop_prev = warning
        elif topic == "/imu/data":
            tracks["w_gyro"].put(t, _r((d.get("angular_velocity") or {}).get("z")))
        elif topic == "/odom":
            pos = ((d.get("pose") or {}).get("pose") or {}).get("position") or {}
            x, y = _num(pos.get("x")), _num(pos.get("y"))
            if x is not None and y is not None:
                tracks["x"].put(t, _r(x))
                tracks["y"].put(t, _r(y))
                yaw = _yaw(((d.get("pose") or {}).get("pose") or {}).get("orientation"))
                if yaw is not None:
                    tracks["yaw"].put(t, _r(yaw, 4))
                if last_xy is not None:
                    dist += math.hypot(x - last_xy[0], y - last_xy[1])
                last_xy = (x, y)
            vx = _num((((d.get("twist") or {}).get("twist") or {}).get("linear") or {}).get("x"))
            if vx is not None:
                max_v = max(max_v, abs(vx))
        elif topic == "/odom/quality":
            tracks["odom_quality"].put(t, _json(d).get("quality"))
        elif topic == "/scan":
            tracks["front_m"].put(t, _r(_front(d, lidar_yaw)))
            scans.put(t, d)
        elif topic.startswith("/range/"):
            ranges.setdefault(topic[len("/range/"):], _Track()).put(t, _r(d.get("range")))
        elif topic == "/mega/tx":
            text = (d.get("data") or "").strip()
            if text and not text.startswith("ROS:PAD"):
                events.append({"t": t, "kind": "tx", "text": text})
        elif topic == "/mega/log":
            text = (d.get("data") or "").strip()
            if text.startswith(MEGA_PREFIXES):
                events.append({"t": t, "kind": "mega", "text": text})

    duration = rel_prev
    n = int(round(duration / STEP))
    grid = [round(i * STEP, 3) for i in range(n + 1)]
    end_reason = meta.get("end_reason") or reason or "unknown"
    events.append({"t": duration, "kind": "end", "text": end_reason})
    events.sort(key=lambda e: e["t"])

    header = {"mode": mode, "start": first, "end": None if first is None else round(first + duration, 3),
              "duration_s": duration, "end_reason": end_reason, "last_why": last_why,
              "distance_m": round(dist, 3), "max_speed_mps": round(max_v, 3), "summary_version": 4}
    header.update(meta)
    header["end_reason"] = end_reason
    series = {"t": grid}
    series.update({k: tr.sample(grid) for k, tr in tracks.items()})
    series["ranges"] = {name: tr.sample(grid) for name, tr in sorted(ranges.items())}
    out = {"header": header, "series": series, "events": events}
    if scans.out():
        out["scan"] = scans.out()
    return out
