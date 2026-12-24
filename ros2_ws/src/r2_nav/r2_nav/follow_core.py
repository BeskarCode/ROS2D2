# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Follow a colour, without ROS: drive towards the colour marker the dome camera sees (/marker)
and stay `distance` m behind it. Same safety as the navigator (nav_core): the safety circle,
slowing down from slow_from, the front sensors' stop distances plus braking, the floor sensor and,
with odometry, where it found a step down (nav_core.DropMemory).
It never backs up. If the camera misses the marker for a moment (under TRACK_S) it keeps after the
lidar points where the person was ("tracking"). Lost for longer, it stops, turns its body towards
where the person was last seen, looks around with the dome for search_s seconds (that side first,
ending facing forward) and then waits, still. Boxed in, it only says so.

Frames as in nav_core: base_link, x forward, y left, + angle = left. The marker's bearing is
relative to the droid (the dome looks forward while following). The ramps (accel,
turn_accel_deg from nav.yaml) are applied here: what step() returns goes to the feet as is.
"""

import math
from dataclasses import dataclass, field

import numpy as np

from r2_nav.bridge_units import BridgeUnits
from r2_nav.nav_core import (DROP_HOLD_M, SIDE_SLOW_MIN, DropMemory, as_points, braking, choose_heading,
                             clearance, floor_bands, floor_problem, inside_ahead, is_floor, is_lidar, nearest_ahead, points_from,
                             sees, stop_cause, wrap, stop_distances, TURN_ROOM, turn_room, reaction_of)  # noqa: F401  (TURN_ROOM: older code imports it from here)
from r2_nav.shaping import shape

STALE = 0.3                  # s: an older marker counts as lost
K_TURN = 1.2                 # rad/s per rad of bearing
K_SPEED = 0.6                # m/s per metre further than `distance`
NEAR = 0.15                  # m: closer than distance + NEAR it waits
CONE = math.radians(6)       # lidar points this close to the bearing are the person
CONE_MAX = 4.0               # m: further lidar points are not the person
DOME_SEARCH = 25             # DM: units while looking around
BLOCKED_AFTER = 4.0          # s blocked before saying so
BLOCKED_REPEAT = 15.0        # s between two "blocked" while it lasts
WIGGLE = 2.0                 # s of dome side to side each time it says it is blocked
GRACE = 1.0                  # s after start(): no marker yet is not "lost" (the camera needs a moment)
MIN_DETECTION_HZ = 15.0      # the slowest marker/gesture rate the timings are made for: STALE and
                             # gesture_core.GAP_S hold at least 3 frames of it
TRACK_S = 1.0                # s after the camera last saw the person that the lidar cluster still counts as them
TRACK_JUMP = 0.3             # m: a cluster further than this from where the person was is someone/something else
TURN_TO_LAST_MAX_S = 2.0     # s at most it turns its body towards where the person was last seen
TURN_TO_LAST = 0.7           # of the turn limit, while it turns that way
STATES = ("following", "tracking", "waiting", "blocked", "searching", "lost", "recentring", "no data", "sensor lost")


def sweep(e, length, first=1):
    """Dome units for a look round of `length` s, e s in: a quarter to the `first` side (+ = right),
    half to the other, a quarter back (net 0)."""
    q = length / 4
    return first * (DOME_SEARCH if e < q or e >= 3 * q else -DOME_SEARCH)


def track_cluster(scan_xy, bearing, dist, max_jump=TRACK_JUMP):
    """The person in the lidar while the camera misses them: the points within 2 x CONE of
    `bearing` whose distance is within max_jump of `dist`. (bearing of their centroid, nearest
    distance), or None."""
    if scan_xy is None or bearing is None or dist is None:
        return None
    p = as_points(scan_xy)
    if not len(p):
        return None
    d = np.hypot(p[:, 0], p[:, 1])
    a = np.arctan2(p[:, 1], p[:, 0]) - bearing
    off = np.abs(np.arctan2(np.sin(a), np.cos(a)))
    sel = p[(off <= 2 * CONE) & (np.abs(d - dist) < max_jump)]
    if not len(sel):
        return None
    c = sel.mean(axis=0)
    return float(math.atan2(c[1], c[0])), float(np.hypot(sel[:, 0], sel[:, 1]).min())


@dataclass
class FollowDecision:
    v: float = 0.0
    w: float = 0.0
    dome: int = 0
    state: str = "no data"
    events: list = field(default_factory=list)
    stopped_by: dict | None = None    # as Decision's (nav_core.stop_cause)
    floor: dict = field(default_factory=dict)


class Follower:
    def __init__(self, follow_cfg, nav_cfg, sensors, drops=None):
        """drops: the steps down it already knows (Come here's outlive its Follower)."""
        self.drops = DropMemory(hold_m=DROP_HOLD_M) if drops is None else drops
        self.fcfg, self.cfg, self.sensors = follow_cfg, nav_cfg, sensors
        self.units = BridgeUnits()   # the bridge's calibration (the node, or Comer, keeps it up to date)
        self.v = self.w = 0.0
        self.last_t = None
        self.lost_since = None       # when the marker went missing (None = seeing it)
        self.blocked_since = None
        self.next_blocked = None     # when the next "blocked" event is due
        self.floor_seen = set()
        self.edges = np.zeros((0, 2))   # base_link: the steps down it remembers now
        self.offset = 0.0            # DM: units x s it has turned the dome away from the front
        self.dome = 0                # what it asked of the dome last step
        self.wiggle_since = None     # dome side to side after saying it is blocked
        self.dt = 0.1
        self.entered = None          # set by start(): until the first marker or GRACE, silence
        self.last_bearing = None     # rad: where the person was last (camera, then lidar while tracking)
        self.last_dist = None        # m: how far
        self.last_seen_t = None      # when the camera last saw them
        self.turned_to_last = 0.0    # rad it has turned towards last_bearing since losing them

    def start(self, now):
        """Follow has just been switched on: give the camera GRACE s to deliver a first marker."""
        self.entered = now
        self.last_bearing = self.last_dist = self.last_seen_t = None

    def reconfigure(self, follow_cfg=None, nav_cfg=None, sensors=None):
        self.fcfg = follow_cfg or self.fcfg
        self.cfg = nav_cfg or self.cfg
        if sensors is not None and sensors != self.sensors:
            self.drops.clear()         # as the navigator: a sensor moved or changed
        self.sensors = self.sensors if sensors is None else sensors   # {} = every sensor ignored

    def _front(self):
        return [n for n, s in self.sensors.items() if not is_lidar(s) and not is_floor(s) and abs(s["yaw_deg"]) < 90]

    def lidar_distance(self, bearing, scan_xy):
        """The nearest lidar point within CONE of the bearing and CONE_MAX of R2, or None. With
        numpy (the scan comes as an N x 2 array); the answer of the last scan is kept, as the node
        asks again for the same tick's state."""
        if scan_xy is None:
            return None
        last = getattr(self, "_lidar_last", None)
        if last is not None and last[0] is scan_xy and last[1] == bearing:
            return last[2]
        p = as_points(scan_xy)
        d = np.hypot(p[:, 0], p[:, 1])
        a = np.arctan2(p[:, 1], p[:, 0]) - bearing
        off = np.abs(np.arctan2(np.sin(a), np.cos(a)))          # wrap(), as nav_core
        near = d[(d <= CONE_MAX) & (off <= CONE)]
        out = float(near.min()) if len(near) else None
        self._lidar_last = (scan_xy, bearing, out)
        return out

    def _distance(self, bearing, area, scan_xy):
        """Metres to the person: the nearest lidar point near the bearing, else from the marker's size."""
        f = self.fcfg
        size = None
        if f.get("area_ref") and area and area > 0:
            size = f["distance"] * math.sqrt(f["area_ref"] / area)
        lidar = self.lidar_distance(bearing, scan_xy)
        # something much nearer than the marker's size says is in the way, not the person
        if lidar is not None and size is not None and lidar < f["distance"] and size > 2 * lidar:
            return size
        return lidar if lidar is not None else size

    def _stop(self, d, state):
        self.v = self.w = 0.0
        d.v = d.w = 0.0
        d.state = state
        return d

    def _recentre(self, d):
        """Dome units that bring it back to the front (0 once there). The marker's bearing is
        relative to the camera: it only follows with the dome facing forward."""
        if self.dt <= 0 or round(self.offset / self.dt) == 0:
            return False
        d.dome = int(max(-DOME_SEARCH, min(DOME_SEARCH, round(-self.offset / self.dt))))
        return True

    def _dome_away(self):
        """The dome is not facing forward: a bearing from before is not relative to the body."""
        return self.dt > 0 and round(self.offset / self.dt) != 0

    def step(self, now, marker, scan_xy, ranges, lost=(), pose=None):
        """One decision. marker: the /marker dict or None; scan_xy: lidar points in base_link or
        None when the lidar is silent; ranges: {name: metres | None} of the sensors reporting;
        lost: sensors that reported and went silent (a front or floor one, or the lidar, stops it);
        pose: (x, y, heading) in odom, or None: no odometry, no memory of the steps down."""
        dt = 0.1 if self.last_t is None else max(0.0, min(0.5, now - self.last_t))
        self.last_t, self.dt = now, dt
        self.offset += self.dome * dt
        self.floor_seen.update(n for n, s in self.sensors.items() if is_floor(s) and ranges.get(n) is not None)
        if pose is not None and not all(math.isfinite(v) for v in pose):
            pose = None
        self.edges = self.drops.see(now, pose, self.sensors, ranges, self.floor_seen)
        front = self._front()
        if any(n in self.sensors and (is_lidar(self.sensors[n]) or is_floor(self.sensors[n]) or n in front) for n in lost):
            d = self._stop(FollowDecision(), "sensor lost")
            d.floor = floor_bands(self.sensors)
            self.dome = 0
            return d
        d = self._step(now, marker, scan_xy, ranges, dt)
        d.floor = floor_bands(self.sensors)
        self.dome = d.dome
        return d

    def _step(self, now, marker, scan_xy, ranges, dt):
        cfg, f = self.cfg, self.fcfg
        d = FollowDecision()
        front = self._front()
        look = lambda b: sees(self.sensors, b, scan_xy is not None, ranges)   # noqa: E731
        if not look(0.0):                      # nothing looks ahead: it does not move blind
            self.blocked_since = self.wiggle_since = None
            return self._stop(d, "no data")

        # ---- just started and no marker yet: wait still, silently, before calling it lost
        if marker is None and self.entered is not None and now - self.entered < GRACE:
            self.blocked_since = self.wiggle_since = None
            return self._stop(d, "waiting")
        if marker is not None:
            self.entered = None

        # ---- lost: stop, look around with the dome, then wait still
        seen = marker is not None and marker.get("seen") and now - marker.get("t", -math.inf) <= STALE
        pts = points_from(scan_xy, ranges, self.sensors)
        if len(self.edges):
            pts = np.vstack((pts, self.edges))
        wm = min(math.radians(cfg["max_turn_deg"]), cfg["max_turn_power"] / self.units.turn_per_radps)
        tracked = None
        if (not seen and self.lost_since is None and self.wiggle_since is None and self.last_seen_t is not None
                and now - self.last_seen_t < TRACK_S and not self._dome_away()):
            # the camera missed them for a moment: keep after the lidar points where they were
            tracked = track_cluster(scan_xy, self.last_bearing, self.last_dist)
        if not seen and tracked is None:
            self.blocked_since = self.wiggle_since = None
            if self.lost_since is None:
                self.lost_since = now
                self.turned_to_last = 0.0
                d.events.append("lost")
            e, s = now - self.lost_since, f["search_s"]
            # first the body turns towards where they were last seen, the dome sweeping that side first
            side = 0 if not self.last_bearing else (1 if self.last_bearing > 0 else -1)
            w_want = 0.0
            if (side and e < TURN_TO_LAST_MAX_S and self.turned_to_last < abs(self.last_bearing)
                    and turn_room(pts, cfg["turn_room"])):
                w_want = side * TURN_TO_LAST * wm
            if e < s:
                d.dome = sweep(e, s, first=-side or 1)          # dome + = right: left (+) bearing sweeps - first
                state = "searching"
            else:
                self._recentre(d)
                state = "lost"
            self.v = 0.0
            _, self.w = shape((0.0, self.w), 0.0, w_want, True, cfg, dt)
            if not w_want and abs(self.w) < 1e-9:
                self.w = 0.0
            self.turned_to_last += abs(self.w) * dt
            d.v, d.w, d.state = 0.0, self.w, state
            return d
        if seen:
            if self.lost_since is not None:
                d.events.append("found")
            self.lost_since = None
            if self.wiggle_since is not None and now - self.wiggle_since < WIGGLE:
                d.dome = sweep(now - self.wiggle_since, WIGGLE)
                return self._stop(d, "blocked")
            self.wiggle_since = None
            if self._recentre(d):
                return self._stop(d, "recentring")

        # ---- what it would like to do
        if seen:
            bearing = marker["bearing"]
            dist = self._distance(bearing, marker.get("area"), scan_xy)
            self.last_bearing, self.last_dist, self.last_seen_t = bearing, dist, now
        else:
            bearing, dist = tracked
            self.last_bearing, self.last_dist = bearing, dist
        vmax = min(f["max_speed"], cfg["max_drive_power"] / self.units.drive_per_mps)
        v_want = 0.0
        if dist is not None and dist >= f["distance"] + NEAR:
            v_want = min(vmax, K_SPEED * (dist - f["distance"]))

        # ---- safety, as the navigator: the way along the bearing, else the best free heading
        R = cfg["safety_radius"]
        direct = clear = clearance(pts, bearing, cfg["half_width"])
        heading = bearing
        # something in the way (not the person) before slow_from: steer round it like the navigator
        if R <= direct < R + cfg["slow_from"] and not (dist is not None and direct >= dist - 0.1):
            heading, clear = choose_heading(pts, bearing, cfg, look)
        stops = stop_distances(self.sensors, cfg)
        brake = braking(self.v, cfg)
        react = max(0.0, self.v) * reaction_of(cfg, self.sensors)   # see Navigator.reaction
        for n in front:
            if stops[n] > 0:
                stops[n] += brake + (react if self.sensors[n].get("type") == "hcsr04" else 0.0)
        too_close = any(ranges.get(n) is not None and stops[n] > 0 and ranges[n] < stops[n] for n in front)
        for n, s in self.sensors.items():
            if is_floor(s) and n in self.floor_seen and n in ranges and floor_problem(s, ranges[n]):
                too_close = True
        # anything inside the safety circle ahead (not only straight ahead) stops it, as the navigator
        if inside_ahead(pts, R + brake, cfg["safety_cone_deg"]) is not None:
            too_close = True
        if not look(heading):                  # only towards where a sensor looks: else turn first
            v_want = 0.0
        slow = lambda x: max(0.0, min(1.0, (x - R) / cfg["slow_from"]))   # noqa: E731
        v_want = min(v_want, vmax * min(slow(clear), max(SIDE_SLOW_MIN, slow(nearest_ahead(pts))))
                     * max(0.0, math.cos(heading)))
        # the way to the person is shut inside the safety circle: stop (it does not go round)
        blocked = (too_close or direct < R or clear < R) and dist is not None and dist >= f["distance"] + NEAR

        if blocked or too_close:
            d.stopped_by = stop_cause(self.sensors, ranges, stops, scan_xy, pts, cfg, brake, self.floor_seen)

        # ---- boxed in: say so after a while, and again now and then; nothing else
        if blocked:
            if self.blocked_since is None:
                self.blocked_since, self.next_blocked = now, now + BLOCKED_AFTER
            if now >= self.next_blocked - 1e-9:
                d.events.append("blocked")
                self.next_blocked += BLOCKED_REPEAT
                self.wiggle_since = now
                d.dome = sweep(0.0, WIGGLE)
        else:
            self.blocked_since = None

        room = turn_room(pts, cfg["turn_room"])
        if blocked or too_close:
            self.v = 0.0                                           # a stop is a stop: no ramp down
            w_want = max(-wm, min(wm, K_TURN * bearing)) if room else 0.0
            d.state = "blocked" if blocked else "waiting"
        else:
            w_want = max(-wm, min(wm, K_TURN * (heading if v_want > 0 else bearing)))
            d.state = "following" if v_want > 0 else "waiting"
            if tracked is not None:
                d.state = "tracking"
        # the navigator's ramps (accel up, decel down; a stop cuts the speed at once)
        self.v, self.w = shape((self.v, self.w), v_want if not (blocked or too_close) else 0.0, w_want,
                               blocked or too_close, cfg, dt)
        self.v = max(0.0, self.v)
        if not room:
            self.w = 0.0
        d.v, d.w = self.v, self.w
        return d
