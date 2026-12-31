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

from r2_nav.nav_core import TIGHT_RAMP, RangeFilter, ramp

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
# The place: a weak speck where R2's looks from elsewhere ended too is a thing, a reflection travels with R2
LOOK_MOVE = 0.10     # m the lidar must have moved: from the same spot a reflection fixed to R2 repeats too
LOOK_S = 5.0         # s a look is kept...
LOOK_EVERY = 0.2     # ...and s between one and the next: 25 looks, 70 KB
LOOK_HITS = 2        # looks that ended there, and at least twice as many as those that went past
LOOK_IN = 0.04       # m: a ray this close to the speck's distance ended at it
LOOK_PAST = 0.10     # m: rays this much longer went past it, there was nothing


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
    the same place GHOST_SCANS scans in a row. A reflection flickers; a thin dark leg stays.
    With the lidar's place in the room (angle_min, x, y, heading, in odom) a speck of any width counts when
    earlier looks from elsewhere ended there too (_stood): that rule only gives things back, it drops none."""

    def __init__(self):
        self.last = []            # [(time, [(x, y), ...])] of the scans before, the newest last
        self.looks = []           # [(time, x, y, heading, ranges)], one every LOOK_EVERY s, the newest last

    def rays(self, now, ranges, intensities, angle_increment, place=None):
        out = self._rays(now, ranges, intensities, angle_increment)
        if place is None:
            self.looks = []
            return out
        r = np.asarray(ranges, dtype=np.float32)
        self.looks = [k for k in self.looks if 0 <= now - k[0] <= LOOK_S and len(k[4]) == len(r)]
        if self.looks and out.any():
            self._stood(out, r, angle_increment, *place)
        if not self.looks or now - self.looks[-1][0] >= LOOK_EVERY:
            self.looks.append((now, *place[1:], r))
        return out

    def _stood(self, out, r, inc, angle_min, x, y, th):
        """Takes out of `out` (the rays to drop) the specks where the looks from elsewhere ended too."""
        far = [k for k in self.looks if math.hypot(k[1] - x, k[2] - y) >= LOOK_MOVE]
        if len(far) < LOOK_HITS:
            return
        kx, ky, kth = np.array([k[1:4] for k in far]).T
        seen, row = np.stack([k[4] for k in far]), np.arange(len(far))[:, None]
        g = np.flatnonzero(out)
        for s in np.split(g, np.flatnonzero(np.diff(g) > 2) + 1):
            m = s[len(s) // 2]
            a = th + angle_min + m * inc
            dx, dy = x + r[m] * math.cos(a) - kx, y + r[m] * math.sin(a) - ky
            d = np.hypot(dx, dy)[:, None]
            ray = np.rint((np.arctan2(dy, dx) - kth - angle_min) / inc).astype(int)[:, None]
            there = seen[row, (ray + np.array([-1, 0, 1])) % len(r)]
            ended = int((np.abs(there - d) <= LOOK_IN).any(1).sum())
            past = int((np.isfinite(there) & (there > d + LOOK_PAST)).all(1).sum())
            if ended >= LOOK_HITS and ended >= 2 * past:
                out[s] = False

    def _rays(self, now, ranges, intensities, angle_increment):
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


BACK_READINGS = 3    # readings after a silence before a sensor counts as back: what its filter needs to say something


class SensorInputs:
    def __init__(self, stale=STALE):
        self.stale = stale
        self.ranges = {}            # name -> (time, raw, filtered)
        self.filters = {}
        self.back = {}              # name -> readings since it came back after a silence, until BACK_READINGS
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
            if use_filter:
                self.back[name] = 0
        if name in self.back:
            self.back[name] += 1
            if self.back[name] >= BACK_READINGS or not use_filter:
                del self.back[name]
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
        self.back.pop(name, None)
        self.filters.pop(name, None)

    def snapshot(self, now, lidar_name=None, odom=None):
        """odom: (x, y, heading) of R2 now, or None when there is no fresh odometry: without it a thin dark
        thing near the lidar cannot be told from a reflection by its place (GhostFilter)."""
        fresh = self.scan and now - self.scan[0] < self.stale
        if fresh and self.scan[1] is None:              # a scan not turned into points yet (only if it counts)
            m, (x, y, yaw) = self._raw
            if callable(m):
                m = m()
            r = m.ranges
            place = None
            if odom is not None:
                c, s = math.cos(odom[2]), math.sin(odom[2])
                place = (m.angle_min, odom[0] + c * x - s * y, odom[1] + s * x + c * y, odom[2] + yaw)
            ghosts = self.ghosts.rays(self.scan[0], r, getattr(m, "intensities", ()), m.angle_increment, place)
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
            if name in self.back:                   # its filter says "nothing" until it has enough: for a floor
                lost.append(name)                   # sensor that would be a hole, remembered for 30 s
                continue
            raw[name], ranges[name] = r, val
        if lidar_name and self.scan:
            ages[lidar_name] = now - self.scan[0]
            if scan_xy is None and self.armed is not None and self.scan[0] >= self.armed:
                lost.append(lidar_name)
        return Snapshot(scan_xy, ranges, raw, sorted(lost), ages)


def shape(out, want_v, want_w, hard_stop, cfg, dt, no_turn=False, quick=False):
    """(v, w) for the feet from the last (v, w) and what the logic wants. no_turn: something is where a
    foot would sweep, the turn is cut down to want_w at once (its ramp is 22 deg from 30 deg/s). quick: a tight curve,
    the turn comes in TIGHT_RAMP times faster."""
    v, w = out
    speeding_up = abs(want_v) > abs(v) and want_v * v >= 0
    v = ramp(v, want_v, (cfg["accel"] if speeding_up else cfg["decel"]) * dt)
    if want_w * w < 0 and abs(want_v) < 0.03:
        # the other way on the spot: from 0. The bridge turns R2 at least at auto_min_turn whatever is asked, so the
        # ramp back through 0 went on pushing the old way for 1.5 s, at full power (2026-12-31)
        w = 0.0
    w = ramp(w, want_w, math.radians(cfg["turn_accel_deg"]) * (TIGHT_RAMP if quick else 1.0) * dt)
    if hard_stop and want_v <= 0:
        v = min(v, 0.0)                             # a stop is a stop: forward speed cut at once (turning keeps its ramp)
    if not cfg["allow_reverse"]:
        v = max(0.0, v)
    return v, (want_w if no_turn and (abs(want_w) < abs(w) or want_w * w < 0) else w)
