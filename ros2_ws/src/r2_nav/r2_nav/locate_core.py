# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Where is R2 on a saved map, from what the lidar sees (pure: numpy, no ROS). It never moves R2.

    loc = Locator(cells, res, ox, oy)       cells: int8 (height, width), -1 / 0..100, as /map
    r = loc.search(points, lidar)           points: N x 2 in base_link, one scan (or several, see join_scans)
    r.found, r.percent, r.place, r.why

1. A field with how far each cell is from the nearest wall.
2. Coarse pass: every free place where R2 fits, at every heading.
3. The best places, apart from each other, are refined one by one.
4. match = points on a wall of the map, less the rays that would go through one.
5. The percent: how often a search like this one was right in simulated houses. It is NOT the match: in an empty
   rectangular room two places match 100 % and only one is right. It looks at the match, at how much better the
   place is than the next different one (lead), and at whether it could slide along (a corridor: grip).

Under MIN_PERCENT it is not a position: found is False, there is no place, and a person says where R2 is.
"""
import math
from dataclasses import dataclass

import numpy as np

OCCUPIED = 65
FREE = 25
RANGE_M = 6.0             # what slam_toolbox puts on the map
WALL_TOL_M = 0.12         # a point this close to a wall is on it
FAR_M = 0.60              # the distance field stops here
BODY_M = 0.25             # R2's centre cannot be closer to a wall
OTHER_M, OTHER_RAD = 0.50, math.radians(25)     # further than this is another place
MIN_POINTS = 40           # once evened out
MIN_PERCENT = 60          # decided 2026-12-31: under this it is not a position
MIN_MATCH, MIN_LEAD = 0.65, 0.08                # under either, never a position
MAX_PERCENT = 99          # never "certain": a person confirms it anyway
# Logistic fit on simulated houses, events and slam_toolbox maps (2026-12-31): match, lead, grip, whole turn
FIT = (-4.803, 3.321, 15.82, 6.06, 0.013, -5.10, 5.90)

NOT_FOUND = "cannot find where R2 is"


@dataclass
class Place:
    x: float
    y: float
    th: float
    match: float          # 0..1, points on walls less rays through walls
    score: float          # finer than match: what places are sorted by


@dataclass
class Result:
    found: bool
    percent: int
    why: str
    place: Place = None   # None when not found
    match: float = 0.0
    lead: float = 0.0
    grip: float = 0.0
    points: int = 0


def percent_of(match, lead, grip, turned):
    """How often a search with these figures was right, 0..MAX_PERCENT."""
    lead, grip, t = min(max(lead, 0.0), 0.4), min(max(grip, 0.0), 0.15), float(turned)
    k = FIT
    z = k[0] + k[1] * match + k[2] * lead + k[3] * grip + t * (k[4] + k[5] * lead + k[6] * grip)
    p = 100.0 / (1.0 + math.exp(-z))
    if match < MIN_MATCH or lead < MIN_LEAD:
        p = min(p, MIN_PERCENT - 1)
    return int(min(p, MAX_PERCENT))


def wall_distance(occupied, res, top=FAR_M):
    """Metres from each cell to the nearest occupied one, up to `top`."""
    r = int(math.ceil(top / res))
    h, w = occupied.shape
    d = np.full((h + 2 * r, w + 2 * r), top, np.float32)
    rows, cols = np.nonzero(occupied)
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            m = math.hypot(dx, dy) * res
            if m < top:
                at = (rows + r + dy, cols + r + dx)
                d[at] = np.minimum(d[at], m)
    return d[r:r + h, r:r + w]


def join_scans(scans, poses, lidar=(0.0, 0.0)):
    """Scans (N x 2, base_link) taken at odometry poses (x, y, th), all in the frame of the LAST pose.
    -> points, and where the lidar was for each one."""
    x1, y1, a1 = poses[-1]
    c1, s1 = math.cos(a1), math.sin(a1)
    points, origins = [], []
    for p, (x, y, a) in zip(scans, poses):
        q = np.vstack((np.asarray(p, float).reshape(-1, 2), [lidar]))
        c, s = math.cos(a), math.sin(a)
        gx = x + c * q[:, 0] - s * q[:, 1] - x1
        gy = y + s * q[:, 0] + c * q[:, 1] - y1
        g = np.c_[c1 * gx + s1 * gy, -s1 * gx + c1 * gy]
        points.append(g[:-1])
        origins.append(np.repeat(g[-1:], len(g) - 1, 0))
    return np.vstack(points), np.vstack(origins)


class Locator:
    def __init__(self, cells, res, ox, oy):
        cells = np.asarray(cells)
        self.res = float(res)
        m = int(math.ceil(1.0 / self.res))             # a margin: falling off the map is being far from any wall
        g = np.full((cells.shape[0] + 2 * m, cells.shape[1] + 2 * m), -1, np.int16)
        g[m:-m, m:-m] = cells
        self.h, self.w = g.shape
        self.x0, self.y0 = float(ox) - m * self.res, float(oy) - m * self.res
        occupied = g >= OCCUPIED
        d = wall_distance(occupied, self.res)
        self.occupied = occupied.ravel()
        self.on_wall = (d.ravel() < max(WALL_TOL_M, 1.25 * self.res)).astype(np.float32)
        self.coarse = np.exp(-0.5 * (d.ravel() / 0.18) ** 2).astype(np.float32)
        self.fine = np.exp(-0.5 * (d.ravel() / max(0.07, 0.8 * self.res)) ** 2).astype(np.float32)
        self.fits = (g >= 0) & (g < FREE) & (d >= BODY_M)
        rows, cols = np.nonzero(self.fits)
        step = max(1, int(round(0.17 / self.res)))
        k = (rows % step == 0) & (cols % step == 0)
        self.free = np.c_[self.x0 + (cols[k] + 0.5) * self.res, self.y0 + (rows[k] + 0.5) * self.res]

    def _index(self, x, y):
        c = ((x - self.x0) / self.res).astype(np.int32)
        r = ((y - self.y0) / self.res).astype(np.int32)
        np.clip(c, 0, self.w - 1, out=c)
        np.clip(r, 0, self.h - 1, out=r)
        return r * self.w + c

    def _coarse(self, p, xy, ths):
        """The score of every (place, heading): (len(xy), len(ths))."""
        out = np.empty((len(xy), len(ths)), np.float32)
        batch = max(1, 400000 // len(p))
        for j, a in enumerate(ths):
            c, s = math.cos(a), math.sin(a)
            rx = (c * p[:, 0] - s * p[:, 1]).astype(np.float32)
            ry = (s * p[:, 0] + c * p[:, 1]).astype(np.float32)
            for i in range(0, len(xy), batch):
                q = xy[i:i + batch]
                out[i:i + batch, j] = self.coarse[self._index(q[:, :1] + rx, q[:, 1:] + ry)].mean(1)
        return out

    def _score(self, p, poses, field=None):
        """The score of each pose (M x 3)."""
        c, s = np.cos(poses[:, 2:]), np.sin(poses[:, 2:])
        i = self._index(poses[:, :1] + c * p[:, 0] - s * p[:, 1], poses[:, 1:2] + s * p[:, 0] + c * p[:, 1])
        return (self.fine if field is None else field)[i].mean(1)

    def refine(self, p, pose):
        """The best pose around this one: smaller and smaller grids."""
        if len(p) > 250:
            p = p[np.random.default_rng(1).permutation(len(p))[:250]]
        best = np.array(pose, float)
        v = float(self._score(p, best[None])[0])
        k = np.arange(-2, 3)
        for d, a in ((0.08, 5.0), (0.04, 2.0), (0.02, 1.0), (0.01, 0.5)):
            grid = np.stack(np.meshgrid(k * d, k * d, k * math.radians(a), indexing="ij"), -1).reshape(-1, 3)
            for _ in range(4):
                s = self._score(p, grid + best)
                i = int(s.argmax())
                if s[i] <= v + 1e-6:
                    break
                v, best = float(s[i]), grid[i] + best
        return best

    def _through_walls(self, p, o, pose):
        """The share of rays that go through a wall of the map before reaching their point."""
        x, y, a = pose
        c, s = math.cos(a), math.sin(a)
        v = p - o
        r = np.hypot(v[:, 0], v[:, 1])
        ok = r > 0.6
        if not ok.any():
            return 0.0
        v, r, o = v[ok] / r[ok, None], r[ok], o[ok]
        t = np.arange(0.2, RANGE_M + 1.5, max(0.05, self.res * 0.7))
        before = t[None] < (r - 0.30)[:, None]
        bx, by = o[:, :1] + v[:, :1] * t, o[:, 1:] + v[:, 1:] * t
        i = self._index(x + c * bx - s * by, y + s * bx + c * by)
        # a wall this same scan sees there (the next ray hit it) does not count: it is a graze, not going through
        r0, c0 = np.divmod(self._index(x + c * p[:, 0] - s * p[:, 1], y + s * p[:, 0] + c * p[:, 1]), self.w)
        seen = np.zeros((self.h, self.w), bool)
        n = int(math.ceil(0.15 / self.res))
        for dr in range(-n, n + 1):
            for dc in range(-n, n + 1):
                seen[np.clip(r0 + dr, 0, self.h - 1), np.clip(c0 + dc, 0, self.w - 1)] = True
        return float((self.occupied[i] & ~seen.ravel()[i] & before).any(1).mean())

    def _judge(self, p, o, pose):
        one = np.array([pose], float)
        through = self._through_walls(p, o, pose)
        return Place(float(pose[0]), float(pose[1]), math.remainder(float(pose[2]), 2 * math.pi),
                     max(0.0, float(self._score(p, one, self.on_wall)[0]) - through),
                     float(self._score(p, one)[0]) - through)

    def _apart(self, scores, xy, ths, n):
        """The n best (place, heading) of the coarse pass, 30 cm or 15 degrees apart."""
        order = np.argsort(scores, axis=None)[::-1][:20000]
        i, j = np.unravel_index(order, scores.shape)
        q = np.c_[xy[i], ths[j]]
        alive, out = np.ones(len(q), bool), []
        while len(out) < n and alive.any():
            b = q[int(alive.argmax())]
            out.append(b)
            turn = np.abs(np.remainder(q[:, 2] - b[2] + math.pi, 2 * math.pi) - math.pi)
            alive &= (np.hypot(q[:, 0] - b[0], q[:, 1] - b[1]) > 0.30) | (turn > math.radians(15))
        return out

    def _usable(self, points, lidar):
        """The points worth using and where the lidar was for each."""
        p = np.asarray(points, float).reshape(-1, 2)
        o = np.broadcast_to(np.asarray(lidar, float), p.shape)
        k = np.isfinite(p).all(1) & (np.hypot(p[:, 0] - o[:, 0], p[:, 1] - o[:, 1]) <= RANGE_M)
        p, o = p[k], o[k]
        if len(p):          # one point per 8 cm square: a near wall weighs no more than a far one
            _, i = np.unique(np.floor(p / 0.08).astype(np.int64), axis=0, return_index=True)
            p, o = p[i], o[i]
        return p, o

    def fit(self, points, lidar, near):
        """The Place that matches best near where a person put R2, however well it does; None with too few points."""
        p, o = self._usable(points, lidar)
        if len(p) < MIN_POINTS:
            return None
        xy, ths = self._near(near)
        few = p[np.random.default_rng(0).permutation(len(p))[:120]]
        return max((self._judge(p, o, self.refine(p, c)) for c in self._apart(self._coarse(few, xy, ths), xy, ths, 6)),
                   key=lambda z: z.score)

    def _near(self, near):
        x, y, th, metres, rad = near
        xy = np.vstack((self.free[np.hypot(self.free[:, 0] - x, self.free[:, 1] - y) <= metres], [[x, y]]))
        ths = np.arange(72) * math.radians(5) if th is None else th + np.arange(-rad, rad + 1e-6, math.radians(5))
        return xy, ths

    def search(self, points, lidar=(0.0, 0.0), near=None, turned=False):
        """lidar: where it is in base_link (one, or one per point from join_scans). near: (x, y, th or None,
        metres, radians), to look only around where a person put R2. turned: the points of almost a whole turn."""
        p, o = self._usable(points, lidar)
        n = len(p)
        if n < MIN_POINTS:
            return Result(False, 0, f"{NOT_FOUND}: the lidar sees too little", points=n)
        xy, ths = self.free, np.arange(72) * math.radians(5)
        if near is not None:
            xy, ths = self._near(near)
        if not len(xy):
            return Result(False, 0, f"{NOT_FOUND}: the map has no free floor", points=n)
        few = p[np.random.default_rng(0).permutation(n)[:120]]             # 120 points do for the coarse pass
        found = [self._judge(p, o, self.refine(p, c)) for c in self._apart(self._coarse(few, xy, ths), xy, ths, 24)]
        places = []
        for z in sorted(found, key=lambda z: -z.score):
            if all(math.hypot(z.x - w.x, z.y - w.y) > OTHER_M
                   or abs(math.remainder(z.th - w.th, 2 * math.pi)) > OTHER_RAD for w in places):
                places.append(z)
        b = places[0]
        lead = min((min(b.score - z.score, b.match - z.match) for z in places[1:5]), default=1.0)
        # grip: what it loses 30 cm further on, in the direction it loses least (a corridor loses nothing)
        slid = np.array([(b.x + 0.3 * math.cos(a), b.y + 0.3 * math.sin(a), b.th + t)
                         for a in np.arange(16) * math.pi / 8 for t in np.radians((-4, -2, 0, 2, 4))])
        grip = float(self._score(p, np.array([[b.x, b.y, b.th]]))[0] - self._score(p, slid).max())
        percent = percent_of(b.match, lead, grip, turned)
        if percent >= MIN_PERCENT:
            return Result(True, percent, "", b, b.match, lead, grip, n)
        if b.match < MIN_MATCH:
            why = "what the lidar sees does not match this map"
        elif grip < 0.06:
            why = "it could be a bit further on or back, as in a corridor"
        else:
            why = "another place on the map looks the same"
        return Result(False, percent, f"{NOT_FOUND}: {why}", None, b.match, lead, grip, n)
