# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Drive calibration, without ROS: guided tests that the builder drives with the controller, what is
measured in each, and the settings that come out of them.

R2 never moves by itself here. The Mega prints the power it sends to the feet as the stick moves them,
the lidar's odometry gives the speed and the IMU the turn, so another droid (other motors, wheels, weight
or floor) gets its own numbers instead of the ones measured by hand on the first one (2026-12-31).

A recording is a Track: samples at 10 Hz of time (s), drive and turn (Sabertooth units), v (m/s along
R2's front) and w (rad/s, left positive). measure(test, track) says what came out and whether it is good
enough; settings(results) turns the good ones into values. What keeps people safe (the safety circle, the
distances, the Mega's own limits) is never touched by it."""
import math
import re
from dataclasses import dataclass

import numpy as np

DT = 0.1
MOVING_V, MOVING_W = 0.04, 0.10     # m/s, rad/s: slower than this R2 is standing
STAND_V = 0.06                      # m/s: a turn "on the spot" is slower than this ahead, by the stick
UNITS_ON = 3                        # units: less is the stick's play
UNITS_HOLD_S = 0.4                  # s a power line of the Mega counts for (it prints ~37 a second while driving)
LIDAR_LAG_S = 0.2                   # s the lidar's odometry is late
STILL_S, ROLL_S, TURN_S = 5.0, 2.0, 1.0
FULL_TURN = math.radians(90)        # what a turn test asks at least

SPEED_LINE = re.compile(r"Motor: FootSpeed: (-?\d+)")
TURN_LINE = re.compile(r"Turnnum: (-?\d+)")


@dataclass(frozen=True)
class Test:
    id: str
    title: str
    ask: str            # what the console tells the driver to do
    kind: str           # still, start, straight, spin, curve, back
    side: int = 0       # 1 left, -1 right
    fast: bool = False


TESTS = (
    Test("still", "Stand still", "Leave the sticks alone for 5 seconds.", "still"),
    Test("start", "Start very slowly", "From standing, push the stick forward little by little until R2 just rolls. Then let go.", "start"),
    Test("straight", "Your normal pace", "Drive straight ahead at the pace you like for 3 or 4 seconds. Then stop.", "straight"),
    Test("spin_slow_left", "Turn on the spot, slowly, left", "From standing, turn left on the spot, slowly, at least a quarter turn.", "spin", 1),
    Test("spin_slow_right", "Turn on the spot, slowly, right", "From standing, turn right on the spot, slowly, at least a quarter turn.", "spin", -1),
    Test("spin_fast_left", "Turn on the spot, fast, left", "Turn left on the spot as fast as you would let R2 go.", "spin", 1, True),
    Test("spin_fast_right", "Turn on the spot, fast, right", "Turn right on the spot as fast as you would let R2 go.", "spin", -1, True),
    Test("curve_left", "Gentle curve, left", "Drive forward in a wide curve to the left.", "curve", 1),
    Test("curve_right", "Gentle curve, right", "Drive forward in a wide curve to the right.", "curve", -1),
    Test("tight_left", "Tight curve, left", "Drive forward slowly in the tightest curve to the left that rolls well.", "curve", 1, True),
    Test("tight_right", "Tight curve, right", "Drive forward slowly in the tightest curve to the right that rolls well.", "curve", -1, True),
    Test("back", "Slowly backwards", "From standing, go back slowly about half a metre. Mind what is behind R2.", "back"),
)
BY_ID = {t.id: t for t in TESTS}


class Track:
    """The samples of one test."""

    def __init__(self, t, drive, turn, v, w):
        self.t, self.drive, self.turn, self.v, self.w = (np.asarray(x, float) for x in (t, drive, turn, v, w))

    def __len__(self):
        return len(self.t)

    def cut(self, a, b):
        return Track(*(x[a:b] for x in (self.t, self.drive, self.turn, self.v, self.w)))


class TrackBuilder:
    """Track from what arrives: the Mega's lines, the lidar's odometry and the gyro (each with its time)."""

    def __init__(self):
        self.units, self.poses, self.gyro, self._drive = [], [], [], 0

    def mega_line(self, t, line):
        """The Mega prints the drive and then the turn; "STOPPED" when the stick is let go."""
        if m := SPEED_LINE.search(line):
            self._drive = int(m[1])
        if m := TURN_LINE.search(line):
            self.units.append((t, self._drive, int(m[1])))
        elif "STOPPED" in line:
            self._drive = 0
            self.units.append((t, 0, 0))

    def pose(self, t, x, y, yaw):
        self.poses.append((t, x, y, yaw))

    def turn_rate(self, t, w):
        self.gyro.append((t, w))

    def track(self):
        if len(self.poses) < 5 or len(self.gyro) < 5:
            return Track([], [], [], [], [])
        o, g = np.array(self.poses), np.array(self.gyro)
        t = np.arange(max(o[0, 0], g[0, 0]), min(o[-1, 0], g[-1, 0]), DT)
        drive, turn = np.zeros(len(t)), np.zeros(len(t))
        if self.units:
            u = np.array(self.units, float)
            i = np.searchsorted(u[:, 0], t, "right") - 1
            ok = (i >= 0) & (t - u[np.maximum(i, 0), 0] <= UNITS_HOLD_S)
            drive, turn = np.where(ok, u[i, 1], 0.0), np.where(ok, u[i, 2], 0.0)
        # ten readings of the gyro round each sample: R2 shakes as it rolls
        k = np.ones(max(1, int(round(DT / max(1e-3, np.median(np.diff(g[:, 0])))))))
        w = np.interp(t, g[:, 0], np.convolve(g[:, 1], k / len(k), "same"))
        v = np.zeros(len(t))
        for n, x in enumerate(t):
            a, b = np.searchsorted(o[:, 0], [x - 0.15, x + 0.2])
            b = min(b, len(o) - 1)
            a = min(a, b - 1)
            th, dt = o[b, 3], max(0.05, o[b, 0] - o[a, 0])
            v[n] = ((o[b, 1] - o[a, 1]) * math.cos(th) + (o[b, 2] - o[a, 2]) * math.sin(th)) / dt
        return Track(t, drive, turn, v, w)


def _runs(mask, least):
    """[(a, b)] of the stretches of mask at least `least` samples long."""
    j = np.flatnonzero(np.diff(np.r_[0, mask.astype(int), 0]))
    return [(int(a), int(b)) for a, b in zip(j[::2], j[1::2]) if b - a >= least]


def _onset(units, speed, moving, lag=0):
    """The power that broke R2 away: what it was given when it began to move (None: it was moving already)."""
    on = _runs(np.abs(speed) > moving, 3)
    if not on or on[0][0] < 2:
        return None
    k = max(0, on[0][0] - lag)
    u = np.abs(units[max(0, k - 1):k + 2])
    return float(u.max()) if u.max() >= UNITS_ON else None


def _ramp(t, x, top):
    """How fast it goes from a tenth to nine tenths of top (units of x per s), or None."""
    a, b = np.flatnonzero(x > 0.1 * top), np.flatnonzero(x > 0.9 * top)
    if not len(a) or not len(b) or b[0] <= a[0]:
        return None
    return float(0.8 * top / (t[b[0]] - t[a[0]]))


def _bad(why, **values):
    return {"ok": False, "why": why, "values": values}


def _ok(**values):
    return {"ok": True, "why": "", "values": {k: v for k, v in values.items() if v is not None}}


def measure(test, tr):
    """{"ok", "why", "values"} of one test. Not ok: why, in words the driver can use; the values it could
    work out come too, so that the driver decides."""
    if len(tr) < 5:
        return _bad("no lidar or IMU readings: R2 cannot see what it does")
    pushed = (np.abs(tr.drive) >= UNITS_ON) | (np.abs(tr.turn) >= UNITS_ON)
    if test.kind == "still":
        if pushed.any():
            return _bad("a stick moved: leave them alone")
        if tr.t[-1] - tr.t[0] < STILL_S - 2 * DT:
            return _bad("too short: 5 seconds")
        noise = dict(noise_v=float(np.percentile(np.abs(tr.v), 95)), noise_w=float(np.percentile(np.abs(tr.w), 95)))
        if noise["noise_v"] > MOVING_V or noise["noise_w"] > MOVING_W:
            return _bad("R2 moved, or something moved round it", **noise)
        return _ok(**noise)
    if not pushed.any():
        return _bad("no power seen: is the foot controller on, and does the Mega print its motor lines (SHADOW_VERBOSE)?")
    return {"start": _start, "straight": _straight, "back": _back, "spin": _spin, "curve": _curve}[test.kind](test, tr)


def _start(_test, tr):
    u = _onset(tr.drive, tr.v, MOVING_V, int(LIDAR_LAG_S / DT))
    if u is None:
        return _bad("start from standing, and push until R2 rolls")
    top = float(np.percentile(tr.v, 95))
    if top <= 0:
        return _bad("R2 went backwards: this one is forward")
    if top > 0.45:
        return _bad("too fast: only until it just rolls", drive_start=u, speed=top)
    return _ok(drive_start=u, speed=top)


def _straight(_test, tr):
    push = np.abs(tr.drive) >= UNITS_ON
    if not push.any():
        return _bad("only turned: push the stick forward")
    top = float(np.percentile(tr.v[push], 90))
    if top < 0.08:
        return _bad("R2 hardly moved ahead", speed=max(0.0, top))
    steady = push & (tr.v > 0.7 * top) & (np.abs(tr.w) < math.radians(12))
    if steady.sum() * DT < ROLL_S:
        return _bad("too short: keep it straight for 3 or 4 seconds", speed=top)
    v, u = float(np.median(tr.v[steady])), float(np.median(np.abs(tr.drive[steady])))
    end = np.flatnonzero(push)[-1]
    after = tr.v[end:end + int(3 / DT)]
    low = np.flatnonzero(after < 0.1 * v)
    return _ok(speed=v, drive_roll=u, units_per_mps=u / v, accel=_ramp(tr.t, tr.v, v),
               decel=float(0.9 * v / max(DT, low[0] * DT)) if len(low) else None)


def _back(_test, tr):
    if np.percentile(-tr.v, 90) < MOVING_V:
        return _bad("R2 did not go back")
    u = _onset(tr.drive, tr.v, MOVING_V, int(LIDAR_LAG_S / DT))
    return _ok(back_start=u, back_speed=float(np.percentile(-tr.v, 80)))


def _spin(test, tr):
    push = np.abs(tr.turn) >= UNITS_ON
    if not push.any():
        return _bad("no turn seen")
    a, b = np.flatnonzero(push)[[0, -1]]
    s = tr.cut(max(0, a - 3), min(len(tr), b + 4))
    turned = float(np.sum(s.w) * DT)
    if turned * test.side < 0 and abs(turned) > math.radians(20):
        return _bad(f"that was to the {'right' if test.side > 0 else 'left'}: this one is to the {'left' if test.side > 0 else 'right'}")
    if np.percentile(np.abs(s.drive), 75) >= 10:
        return _bad("only turn: the stick was forward or back too")
    going = np.abs(s.w) > MOVING_W
    if not going.any() or abs(turned) < FULL_TURN:
        return _bad("too little: at least a quarter turn", turned_deg=math.degrees(abs(turned)))
    rate = float(np.percentile(np.abs(s.w), 75))
    w = np.abs(s.w)
    pushing = np.abs(s.turn) >= UNITS_ON
    stuck = _runs(pushing & (w < MOVING_W), 1)
    ahead = float(np.sum(s.v) * DT)             # turning, one foot holds more than the other: R2 creeps
    return _ok(turn_start=_onset(s.turn, s.w, MOVING_W), turn_hold=float(np.median(np.abs(s.turn[going & pushing]))) if (going & pushing).any() else None,
               turn_peak=float(np.percentile(np.abs(s.turn), 95)), rate=rate, turn_accel=_ramp(s.t, w, rate),
               creep=ahead / abs(turned), stuck_s=max((j - i for i, j in stuck), default=0) * DT, turned_deg=math.degrees(abs(turned)))


def _curve(test, tr):
    on = (tr.v > 0.08) & (np.abs(tr.w) > MOVING_W)
    if on.sum() * DT < TURN_S:
        return _bad("too short: a longer curve, rolling all the way")
    if np.sum(tr.w[on]) * test.side < 0:
        return _bad(f"that was to the {'right' if test.side > 0 else 'left'}: this one is to the {'left' if test.side > 0 else 'right'}")
    v, w = float(np.median(tr.v[on])), float(np.median(np.abs(tr.w[on])))
    u = float(np.median(np.abs(tr.turn[on])))
    return _ok(speed=v, rate=w, radius=v / w, turn_roll=u, turn_units_per_radps=u / w, drive_roll=float(np.median(np.abs(tr.drive[on]))))


def _check(what, ok, bad=False):
    return {"what": what, "state": "bad" if bad else "ok" if ok else "wait"}


def checks(test, tr, done=False):
    """[{what, state: ok, wait, bad}]: what this test expects and what has been seen of it so far, for the
    console to tick while it is driven. Measured as measure() does. done: what is still missing is bad."""
    side = "left" if test.side > 0 else "right"
    few = len(tr) < 5
    pushed = (np.abs(tr.drive) >= UNITS_ON) | (np.abs(tr.turn) >= UNITS_ON)
    if test.kind == "still":
        moved = not few and (np.percentile(np.abs(tr.v), 95) > MOVING_V or np.percentile(np.abs(tr.w), 95) > MOVING_W)
        out = [_check("The sticks alone", not few, bool(pushed.any())), _check("R2 does not move", not few, bool(moved)),
               _check("5 seconds", not few and tr.t[-1] - tr.t[0] >= STILL_S - 2 * DT)]
    elif test.kind == "spin":
        # from a little before the push to a little after, as _spin does
        on = np.flatnonzero(np.abs(tr.turn) >= UNITS_ON)
        s = tr.cut(max(0, on[0] - 3), min(len(tr), on[-1] + 4)) if len(on) else tr.cut(0, 0)
        turned = float(np.sum(s.w) * DT) * test.side
        out = [_check(f"Turns to the {side}", turned > math.radians(20), turned < -math.radians(20)),
               _check("At least a quarter turn", turned >= FULL_TURN),
               _check("Only turning: the stick not forward nor back", len(s) > 0,
                      len(s) > 0 and bool(np.percentile(np.abs(s.drive), 75) >= 10))]
    elif test.kind == "curve":
        on = (tr.v > 0.08) & (np.abs(tr.w) > MOVING_W)
        turned = float(np.sum(tr.w[on]) * DT) * test.side
        out = [_check("Rolls forward", bool((tr.v > 0.08).sum() >= 3)),
               _check(f"Turns to the {side}", turned > math.radians(5), turned < -math.radians(5)),
               _check("Both at once for a second or more", on.sum() * DT >= TURN_S)]
    elif test.kind == "back":
        back = not few and bool(np.percentile(-tr.v, 90) >= MOVING_V)
        out = [_check("You push the stick", bool(pushed.any())), _check("R2 goes back", back, bool((tr.v > 0.15).sum() >= 5))]
    elif test.kind == "start":
        u = None if few else _onset(tr.drive, tr.v, MOVING_V, int(LIDAR_LAG_S / DT))
        top = 0.0 if few else float(np.percentile(tr.v, 95))
        early = not few and u is None and len(_runs(np.abs(tr.v) > MOVING_V, 3)) > 0
        out = [_check("Starts from standing", u is not None, early), _check("R2 rolls forward", u is not None and top > 0, u is not None and top <= 0),
               _check("Slowly", u is not None and 0 < top <= 0.45, top > 0.45)]
    else:
        push = np.abs(tr.drive) >= UNITS_ON
        top = float(np.percentile(tr.v[push], 90)) if push.any() else 0.0
        steady = push & (tr.v > 0.7 * top) & (np.abs(tr.w) < math.radians(12))
        out = [_check("R2 goes forward", top >= 0.08, top < 0 and float(np.percentile(-tr.v[push], 90)) >= 0.08),
               _check("Straight and steady for 2 seconds", top >= 0.08 and steady.sum() * DT >= ROLL_S)]
    return [{**c, "state": "bad"} if done and c["state"] == "wait" else c for c in out]


def live(tr):
    """What is being measured right now, for the console: {} until the lidar and the IMU speak."""
    if len(tr) < 5:
        return {}
    last = lambda x: float(np.mean(x[-3:]))
    return {"speed": last(tr.v), "rate": last(tr.w), "drive": float(tr.drive[-1]), "turn": float(tr.turn[-1]),
            "turned_deg": math.degrees(float(np.sum(tr.w) * DT)), "moved": float(np.sum(tr.v) * DT)}


def _mean(results, ids, key):
    x = [results[i]["values"][key] for i in ids if i in results and key in results[i]["values"]]
    return sum(x) / len(x) if x else None


# what an automatic mode may take from the builder's style, whatever it was: (least, most)
LIMITS = {"max_speed": (0.15, 0.40), "accel": (0.10, 0.50), "decel": (0.15, 0.60), "max_turn_deg": (15, 34),
          "turn_accel_deg": (10, 60), "tight_speed": (0.10, 0.25), "auto_start": (4, 20), "auto_turn_start": (6, 30),
          "auto_turn_gentle": (10, 36), "auto_creep_units": (0, 12), "creep_m_per_rad": (0.0, 0.5),
          "drive_units_per_mps": (15, 150), "turn_units_per_radps": (10, 100)}


def settings(results):
    """{name: value} from the tests that were kept (results: {test id: measure's dict}). Only what was
    measured: a test left out leaves its settings as they are."""
    spins = [t.id for t in TESTS if t.kind == "spin"]
    slow, fast = [i for i in spins if "slow" in i], [i for i in spins if "fast" in i]
    gentle, tight = ["curve_left", "curve_right"], ["tight_left", "tight_right"]
    deg = lambda x: None if x is None else math.degrees(x)
    of = lambda i, k: results.get(i, {}).get("values", {}).get(k)
    starts = _mean(results, slow, "turn_start")
    drive_start = of("start", "drive_start")
    creep = _mean(results, slow + fast, "creep")
    raw = {
        "max_speed": of("straight", "speed"), "accel": of("straight", "accel"), "decel": of("straight", "decel"),
        "drive_units_per_mps": of("straight", "units_per_mps"),
        "max_turn_deg": deg(_mean(results, slow, "rate")), "turn_accel_deg": deg(_mean(results, slow, "turn_accel")),
        "tight_speed": _mean(results, tight, "speed"),
        "turn_units_per_radps": _mean(results, gentle + tight, "turn_units_per_radps"),
        # a start begins well under what breaks R2 away, and goes on gently from near it
        "auto_start": None if drive_start is None else 0.6 * drive_start,
        "auto_turn_start": None if starts is None else 0.6 * starts,
        "auto_turn_gentle": None if starts is None else 0.9 * starts,
        "creep_m_per_rad": None if creep is None else max(0.0, creep),
        "auto_creep_units": None if creep is None else (0.0 if creep < 0.05 else 0.6 * (drive_start or 14)),
    }
    out = {}
    for k, x in raw.items():
        if x is not None and math.isfinite(x):
            lo, hi = LIMITS[k]
            x = min(hi, max(lo, x))
            out[k] = int(round(x)) if k.startswith("auto_") or k.endswith("_deg") else round(x, 2)
    return out
