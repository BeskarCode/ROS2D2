# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Between the topics and the navigation logic, and between the logic and the feet, without ROS.
The navigator node, the follow node and the closed-loop tests use the same code.

SensorInputs keeps the last reading of each sensor, filtered as it arrives (not at the 10 Hz
tick), says how old each one is, and which went silent after reporting: a sensor that stops
reporting is a sensor lost, never "nothing there".

shape() turns what the logic wants into what goes to the feet: up with `accel`, down with `decel`,
and a hard stop cuts the forward speed at once (no ramp down when something is in the way).
"""
import math

import numpy as np

from r2_nav.nav_core import RangeFilter, ramp

STALE = 0.5          # s: a sensor older than this is not reporting


GHOST_NEAR = 0.7     # m from the lidar: farther, a speck stops nobody
GHOST_WEAK = 6       # intensity: things under 1 m give 13 or more (95 %), the reflections 2-4
GHOST_WIDE = 0.03    # m: a weak thing narrower than this is a reflection
GHOST_SURE = 0.08    # m: a weak thing at least this wide counts at once (a black shoe, a leg); in between, several
                     # reflections side by side look like one thing for a scan (7.5 cm at most): it must stay
GHOST_SCANS = 3      # scans in a row at the same place (0.2 s): 1 false obstacle in 4118 scans, 92 without
GHOST_MOVE = 0.05    # m a thing may move from one scan to the next, seen from the lidar
GHOST_GAP_S = 0.35   # s without scans: nothing to compare with, everything counts
GHOST_JOIN = 0.05    # m between rays next to each other of the same thing


def ghost_rays(ranges, intensities, angle_increment, doubtful=None):
    """Which rays are reflections, not things: near, weak and narrow, all three (2026-12-28: 283 of 284
    lidar stops on the droid came from them). Every other ray counts as always; with no intensities (or
    all as weak: a simulator) none is a reflection. doubtful: a list that gets the weak things between
    GHOST_WIDE and GHOST_SURE wide, as (their rays, x, y seen from the lidar)."""
    r = np.asarray(ranges, dtype=np.float64)
    out = np.zeros(len(r), dtype=bool)
    q = np.asarray(intensities, dtype=np.float64)
    if len(q) != len(r) or not len(r) or not (q > GHOST_WEAK).any():
        return out
    near = np.flatnonzero(np.isfinite(r) & (r > 0.0) & (r < GHOST_NEAR + GHOST_JOIN))
    if not len(near):
        return out
    new = (np.diff(near) > 2) | (np.abs(np.diff(r[near])) > GHOST_JOIN)
    groups = np.split(near, np.flatnonzero(new) + 1)
    if len(groups) > 1 and groups[0][0] + len(r) - groups[-1][-1] <= 2 and abs(r[groups[0][0]] - r[groups[-1][-1]]) <= GHOST_JOIN:
        groups[0] = np.concatenate((groups.pop(), groups[0]))        # one thing across the scan's ends
    for g in groups:
        span = (g[-1] - g[0]) % len(r) + 1
        d = r[g].min()
        if d < GHOST_NEAR and q[g].max() <= GHOST_WEAK:
            wide = span * abs(angle_increment) * d
            if wide < GHOST_WIDE:
                out[g] = True
            elif wide < GHOST_SURE and doubtful is not None:
                m = g[len(g) // 2]
                doubtful.append((g, r[m] * np.cos(m * angle_increment), r[m] * np.sin(m * angle_increment)))
    return out


class GhostFilter:
    """ghost_rays() scan after scan: a weak thing GHOST_WIDE to GHOST_SURE wide counts once it has been at
    the same place GHOST_SCANS scans in a row. A reflection flickers; a thin dark leg stays."""

    def __init__(self):
        self.last = []            # [(time, [(x, y), ...])] of the scans before, the newest last

    def rays(self, now, ranges, intensities, angle_increment):
        doubtful = []
        out = ghost_rays(ranges, intensities, angle_increment, doubtful)
        if self.last and not 0 <= now - self.last[-1][0] <= GHOST_GAP_S:
            self.last = []
        if len(self.last) >= GHOST_SCANS - 1:             # else nothing to compare with: everything counts
            for g, x, y in doubtful:
                if not all(any(math.hypot(x - a, y - b) <= GHOST_MOVE * k for a, b in seen)
                           for k, (_, seen) in enumerate(reversed(self.last), 1)):
                    out[g] = True
        self.last = (self.last + [(now, [(x, y) for _, x, y in doubtful])])[-(GHOST_SCANS - 1):]
        return out


_TRIG = {}       # (rays, angle_min, angle_increment, yaw) -> (cos, sin) of every ray


def scan_points(ranges, angle_min, angle_increment, range_min, range_max, x=0.0, y=0.0, yaw=0.0):
    """A LaserScan's rays as points in base_link (an N x 2 array) for a lidar at (x, y) turned yaw
    radians; rays with no echo or out of range are left out. The navigator and the follow node use
    it; the angles' cos and sin are worked out once per scan geometry."""
    r = np.asarray(ranges, dtype=np.float64)
    key = (len(r), angle_min, angle_increment, yaw)
    trig = _TRIG.get(key)
    if trig is None:
        a = angle_min + np.arange(len(r)) * angle_increment + yaw
        trig = _TRIG[key] = (np.cos(a), np.sin(a))
        if len(_TRIG) > 8:                      # the lidar's settings changed: keep only the new ones
            _TRIG.clear()
            _TRIG[key] = trig
    with np.errstate(invalid="ignore"):
        ok = np.isfinite(r) & (r >= range_min) & (r <= range_max)
    r = r[ok]
    return np.column_stack((x + r * trig[0][ok], y + r * trig[1][ok]))


def lidar_pose(lidar):
    """(x, y, yaw radians) of the lidar from sensors.yaml, or the origin when there is none."""
    return (lidar["x"], lidar["y"], math.radians(lidar["yaw_deg"])) if lidar else (0.0, 0.0, 0.0)


class Snapshot:
    def __init__(self, scan_xy, ranges, raw, lost, ages):
        self.scan_xy = scan_xy      # lidar points in base_link, or None when the lidar is silent
        self.ranges = ranges        # {name: metres | None} of the distance sensors reporting (filtered)
        self.raw = raw              # the same, unfiltered
        self.lost = lost            # names that reported and went silent (the lidar: since the mode started)
        self.ages = ages            # {name: s since its last reading}


class SensorInputs:
    def __init__(self, stale=STALE):
        self.stale = stale
        self.ranges = {}            # name -> (time, raw, filtered)
        self.filters = {}
        self.scan = None            # (time, points)
        self.ghosts = GhostFilter()
        self.armed = None           # when the current mode started (the lidar may only spin from then on)

    def arm(self, now):
        self.armed = now

    def disarm(self):
        self.armed = None

    def on_range(self, name, now, reading, use_filter=True):
        """reading: metres, or None when the sensor sees nothing."""
        f = self.filters.setdefault(name, RangeFilter())
        prev = self.ranges.get(name)
        if prev is not None and now - prev[0] >= self.stale:
            f.reset()                               # back after a silence: no old history mixed in
        self.ranges[name] = (now, reading, f.update(reading) if use_filter else reading)

    def on_scan(self, now, points):
        self.scan = (now, points)

    def on_scan_msg(self, now, msg, pose):
        """A LaserScan as it arrives: turned into points only when a snapshot needs them (at the
        10 Hz tick of a mode that is on), not for every scan. `msg` may also be a function that
        returns it (a raw subscription's bytes, deserialized only then)."""
        self.scan = (now, None)
        self._raw = (msg, pose)

    def forget(self, name):
        """An ignored sensor: as if it had never reported."""
        self.ranges.pop(name, None)
        self.filters.pop(name, None)

    def snapshot(self, now, lidar_name=None):
        fresh = self.scan and now - self.scan[0] < self.stale
        if fresh and self.scan[1] is None:              # a scan not turned into points yet (only if it counts)
            m, (x, y, yaw) = self._raw
            if callable(m):
                m = m()
            r = m.ranges
            ghosts = self.ghosts.rays(self.scan[0], r, getattr(m, "intensities", ()), m.angle_increment)
            if ghosts.any():
                r = np.where(ghosts, np.inf, r)
            self.scan = (self.scan[0], scan_points(r, m.angle_min, m.angle_increment,
                                                   m.range_min, m.range_max, x, y, yaw))
        scan_xy = self.scan[1] if fresh else None
        ranges, raw, ages, lost = {}, {}, {}, []
        for name, (t, r, val) in self.ranges.items():
            ages[name] = now - t
            if now - t >= self.stale:
                lost.append(name)                   # it reported, then went silent
                self.filters.get(name, RangeFilter()).reset()
                continue
            raw[name], ranges[name] = r, val
        if lidar_name and self.scan:
            ages[lidar_name] = now - self.scan[0]
            if scan_xy is None and self.armed is not None and self.scan[0] >= self.armed:
                lost.append(lidar_name)
        return Snapshot(scan_xy, ranges, raw, sorted(lost), ages)


def shape(out, want_v, want_w, hard_stop, cfg, dt, no_turn=False):
    """(v, w) for the feet from the last (v, w) and what the logic wants. no_turn: something is where a
    foot would sweep, the turn is cut down to want_w at once (its ramp is 22 deg from 30 deg/s)."""
    v, w = out
    speeding_up = abs(want_v) > abs(v) and want_v * v >= 0
    v = ramp(v, want_v, (cfg["accel"] if speeding_up else cfg["decel"]) * dt)
    w = ramp(w, want_w, math.radians(cfg["turn_accel_deg"]) * dt)
    if hard_stop and want_v <= 0:
        v = min(v, 0.0)                             # a stop is a stop: forward speed cut at once (turning keeps its ramp)
    if not cfg["allow_reverse"]:
        v = max(0.0, v)
    return v, (want_w if no_turn and (abs(want_w) < abs(w) or want_w * w < 0) else w)
