# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""A rolling grid in odom that remembers, for a few seconds, where a sonar or ToF saw something.

The distance sensors only look ahead (and a little to the sides): a low box the lidar passes over
is seen while R2 drives towards it and forgotten once it is beside R2, or once the floor ToF's
beam passes over it. The memory keeps it where it was, in odom, until decay_s has gone by.

The grid is centred on R2 and moves with it: when R2 is more than size_m / 4 from the grid's centre
the grid is shifted by whole cells and what falls off is forgotten. All numpy, no Python loop over
the cells.

Each cell also keeps which sensors put it there (one bit each). When one of them looks through the
cell again and sees further, it is gone for that sensor (free); a cell no sensor holds any more is
forgotten. Another sensor seeing past it does not count: the front ToF looks over a low box the
floor ToF saw. A cell also keeps the exact odom point of its latest hit, and the cone test of free
uses that point, not the cell's centre: with coarse cells the centre can be well off the hit.

Cells older than decay_s are wiped as time goes, so raising decay_s later does not bring them back."""
import math

import numpy as np

FREE_MARGIN = 0.10        # m: a reading must reach this far past a cell to say it is free (noise, cell size)
CONE_EPS = 1e-6          # rad: a hit put on the edge of its own cone (points_from) is in it despite rounding


class ObstacleMemory:
    def __init__(self, size_m=4.0, cell_m=0.05, decay_s=6.0):
        self.cell = float(cell_m)
        self.n = max(1, int(round(size_m / cell_m)))
        self.size = self.n * self.cell
        self.decay_s = float(decay_s)
        self.t = np.full((self.n, self.n), -np.inf)      # when each cell last saw something
        self.src = np.zeros((self.n, self.n), dtype=np.int64)   # which sensors put it there (bits)
        self.hx = np.full((self.n, self.n), np.nan)       # exact odom x, y of each cell's latest hit
        self.hy = np.full((self.n, self.n), np.nan)
        self.centre = None                                # (x, y) in odom of the grid's centre, on a cell edge
        self.any = False

    def clear(self):
        self.t.fill(-np.inf)
        self.src.fill(0)
        self.hx.fill(np.nan)
        self.hy.fill(np.nan)
        self.any = False

    def _snap(self, x, y):
        return (round(x / self.cell) * self.cell, round(y / self.cell) * self.cell)

    def _follow(self, pose):
        """Keep the grid centred near R2: shift it (whole cells) once R2 is size/4 away."""
        if self.centre is None:
            self.centre = self._snap(pose[0], pose[1])
            return
        dx, dy = pose[0] - self.centre[0], pose[1] - self.centre[1]
        if max(abs(dx), abs(dy)) <= self.size / 4:
            return
        new = self._snap(pose[0], pose[1])
        sx = int(round((new[0] - self.centre[0]) / self.cell))
        sy = int(round((new[1] - self.centre[1]) / self.cell))
        self.centre = new
        if not self.any:
            return
        if abs(sx) >= self.n or abs(sy) >= self.n:
            self.clear()
            return
        # cell (i, j) now holds what was at (i + sx, j + sy); the stripe that comes in is empty
        self.t = np.roll(self.t, (-sx, -sy), axis=(0, 1))
        self.src = np.roll(self.src, (-sx, -sy), axis=(0, 1))
        self.hx = np.roll(self.hx, (-sx, -sy), axis=(0, 1))
        self.hy = np.roll(self.hy, (-sx, -sy), axis=(0, 1))
        rows = slice(self.n - sx, None) if sx > 0 else slice(None, -sx) if sx < 0 else None
        cols = slice(self.n - sy, None) if sy > 0 else slice(None, -sy) if sy < 0 else None
        for a, empty in ((self.t, -np.inf), (self.src, 0), (self.hx, np.nan), (self.hy, np.nan)):
            if rows is not None:
                a[rows, :] = empty
            if cols is not None:
                a[:, cols] = empty

    def add(self, now, pose, pts_base, source=1):
        """Remember points (N x 2, base_link) seen at pose (x, y, theta in odom) by the sensor(s) whose
        bit is source."""
        self._follow(pose)
        p = np.asarray(pts_base, dtype=np.float64).reshape(-1, 2)
        if not len(p):
            return
        c, s = math.cos(pose[2]), math.sin(pose[2])
        ox = pose[0] + c * p[:, 0] - s * p[:, 1]
        oy = pose[1] + s * p[:, 0] + c * p[:, 1]
        i = np.floor((ox - self.centre[0]) / self.cell + self.n / 2).astype(int)
        j = np.floor((oy - self.centre[1]) / self.cell + self.n / 2).astype(int)
        ok = (i >= 0) & (i < self.n) & (j >= 0) & (j < self.n)
        if ok.any():
            self.t[i[ok], j[ok]] = now
            self.src[i[ok], j[ok]] |= source
            self.hx[i[ok], j[ok]] = ox[ok]
            self.hy[i[ok], j[ok]] = oy[ok]
            self.any = True

    def free(self, pose, views):
        """views: [(source bit, x, y, yaw, half cone, reading)] in base_link (m, rad): that sensor sees
        nothing nearer than reading across its cone, so the cells it put there nearer than that are
        no longer its."""
        if not self.any or not views:
            return
        i, j = np.nonzero(self.src)
        if not len(i):
            return
        ox = self.hx[i, j] - pose[0]              # the exact hit, not the cell's centre
        oy = self.hy[i, j] - pose[1]
        c, s = math.cos(pose[2]), math.sin(pose[2])
        bx, by = c * ox + s * oy, -s * ox + c * oy
        src = self.src[i, j]
        for bit, x, y, yaw, half, reading in views:
            rx, ry = bx - x, by - y
            dist = np.hypot(rx, ry)
            off = np.abs((np.arctan2(ry, rx) - yaw + math.pi) % (2 * math.pi) - math.pi)
            past = (src & bit).astype(bool) & (off <= half + CONE_EPS) & (dist < reading - FREE_MARGIN)
            src = np.where(past, src & ~bit, src)
        self.src[i, j] = src
        gone = src == 0
        self.t[i[gone], j[gone]] = -np.inf
        self.hx[i[gone], j[gone]] = np.nan
        self.hy[i[gone], j[gone]] = np.nan

    def _expire(self, now):
        """Wipe the cells older than decay_s, so a longer decay_s set later does not bring them back."""
        old = (self.t <= now - self.decay_s) & (self.src != 0)
        if old.any():
            self.t[old] = -np.inf
            self.src[old] = 0
            self.hx[old] = np.nan
            self.hy[old] = np.nan

    def points(self, now, pose):
        """The centres of the cells that saw something less than decay_s ago and are within size_m / 2 of
        R2, N x 2 in base_link."""
        self._follow(pose)
        if not self.any:
            return np.empty((0, 2))
        self._expire(now)
        i, j = np.nonzero(self.t > now - self.decay_s)
        if not len(i):
            return np.empty((0, 2))
        ox = self.centre[0] + (i - self.n / 2 + 0.5) * self.cell - pose[0]
        oy = self.centre[1] + (j - self.n / 2 + 0.5) * self.cell - pose[1]
        near = np.hypot(ox, oy) <= self.size / 2        # what the grid still holds beyond its half-size round R2 is dropped
        ox, oy = ox[near], oy[near]
        c, s = math.cos(pose[2]), math.sin(pose[2])
        return np.column_stack((c * ox + s * oy, -s * ox + c * oy))
