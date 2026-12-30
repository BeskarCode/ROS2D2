"""Localization watch: is the map->odom pose trustworthy?

Pure module (numpy only, no rclpy). The state is "unknown" until the first
map->odom transform, "lost" when the transform is stale, jumps, or the scan
stops matching the map, and "ok" only after a sustained good scan-to-map match
with a fresh transform. Without a map->odom it never becomes "ok".
"""
import math

import numpy as np

from r2_nav.grid_map import OCCUPIED_AT

MIN_POINTS = 30


def match_ratio(grid, pose_map, scan_xy, tol_cells=1, max_range=8.0):
    """Fraction of scan points (base_link frame, within max_range) that land on
    an occupied cell dilated by tol_cells in the map. Points outside the map
    count as misses. None when fewer than MIN_POINTS usable points."""
    pts = np.asarray(scan_xy, dtype=float).reshape(-1, 2)
    keep = np.isfinite(pts).all(axis=1)
    pts = pts[keep]
    pts = pts[np.hypot(pts[:, 0], pts[:, 1]) <= max_range]
    if len(pts) < MIN_POINTS:
        return None
    x, y, th = pose_map
    c, s = math.cos(th), math.sin(th)
    wx = x + c * pts[:, 0] - s * pts[:, 1]
    wy = y + s * pts[:, 0] + c * pts[:, 1]
    col = np.floor((wx - grid.origin_x) / grid.resolution).astype(int)
    row = np.floor((wy - grid.origin_y) / grid.resolution).astype(int)
    occ = grid.cells >= OCCUPIED_AT
    t = max(0, int(tol_cells))
    pad = np.zeros((grid.height + 2 * t, grid.width + 2 * t), dtype=bool)
    pad[t:t + grid.height, t:t + grid.width] = occ
    hits = 0
    for r, k in zip(row, col):
        if not (0 <= r < grid.height and 0 <= k < grid.width):
            continue
        if pad[r:r + 2 * t + 1, k:k + 2 * t + 1].any():
            hits += 1
    return hits / len(pts)


def _angle_diff(a, b):
    return abs(math.atan2(math.sin(a - b), math.cos(a - b)))


class LocalizationWatch:
    def __init__(self, tf_stale_s=1.0, jump_m=0.30, jump_rad=0.26,
                 min_match=0.5, ok_match=0.6, bad_s=3.0, good_s=2.0,
                 match_stale_s=5.0):
        self.tf_stale_s = tf_stale_s
        self.jump_m = jump_m
        self.jump_rad = jump_rad
        self.min_match = min_match
        self.ok_match = ok_match
        self.bad_s = bad_s
        self.good_s = good_s
        self.match_stale_s = match_stale_s
        self._pose = None
        self._last_tf = None
        self._last_match = None     # time of the last non-None match
        self._lost = False          # latched until good_s of good matches
        self._ok = False            # kept through a short bad streak
        self._why = ""
        self._good_since = None
        self._bad_since = None

    @property
    def why(self):
        return self._why

    def tf_fresh(self, now):
        """map -> odom keeps coming: slam_toolbox is working, whatever the match says."""
        return self._last_tf is not None and now - self._last_tf <= self.tf_stale_s

    def _lose(self, why):
        self._lost = True
        self._ok = False
        self._why = why
        self._good_since = None

    def on_map_odom(self, now, x, y, th, odom_pose=None):
        """Feed a map->odom transform (x, y, th).

        odom_pose=(x, y, th) is R2's odom->base_link pose at that time. When
        given, the translational jump is measured on R2's pose in the map
        frame (the same odom pose through the old and the new transform), so
        a small heading correction far from the odom origin is not a jump.
        Without it the jump is measured at the odom origin.
        """
        if self._last_tf is not None and now - self._last_tf > self.tf_stale_s:
            self._lose("map->odom was stale")
        if not all(math.isfinite(v) for v in (x, y, th)):
            self._lose("map->odom is not finite")
            self._last_tf = now
            return
        if self._pose is not None:
            px, py, pth = self._pose
            if odom_pose is not None and all(
                    math.isfinite(v) for v in odom_pose[:2]):
                ox, oy = odom_pose[0], odom_pose[1]
                oc, os_ = math.cos(pth), math.sin(pth)
                nc, ns = math.cos(th), math.sin(th)
                dist = math.hypot(
                    (x + nc * ox - ns * oy) - (px + oc * ox - os_ * oy),
                    (y + ns * ox + nc * oy) - (py + os_ * ox + oc * oy))
            else:
                dist = math.hypot(x - px, y - py)
            if (dist > self.jump_m
                    or _angle_diff(th, pth) > self.jump_rad):
                self._lose("map->odom jumped")
        self._pose = (x, y, th)
        self._last_tf = now

    def on_match(self, now, ratio):
        if ratio is None or self._last_tf is None:
            return
        if not math.isfinite(ratio):
            ratio = 0.0
        if not self._match_fresh(now):
            # a gap in the matches voids any streak and the ok that rested on it
            self._good_since = None
            self._bad_since = None
            self._ok = False
        self._last_match = now
        if ratio >= self.ok_match:
            self._bad_since = None
            if self._good_since is None:
                self._good_since = now
        else:
            self._good_since = None
            if ratio < self.min_match:
                if self._bad_since is None:
                    self._bad_since = now
            else:
                self._bad_since = None
        self._update(now)

    def _match_fresh(self, now):
        return (self._last_match is not None
                and now - self._last_match <= self.match_stale_s)

    def _update(self, now):
        if self._last_tf is None:
            return
        if now - self._last_tf > self.tf_stale_s:
            self._lose("map->odom is stale")
        if self._bad_since is not None and now - self._bad_since >= self.bad_s:
            self._lose("scan does not match the map")
        if (self._good_since is not None
                and now - self._good_since >= self.good_s
                and now - self._last_tf <= self.tf_stale_s
                and self._match_fresh(now)):
            self._lost = False
            self._ok = True
            self._why = ""
        elif not self._match_fresh(now):
            self._ok = False
            self._good_since = None

    def state(self, now):
        if self._last_tf is None:
            return "unknown"
        self._update(now)
        if self._lost:
            return "lost"
        if self._ok:
            return "ok"
        if not self._match_fresh(now):
            self._why = "no scan match"
        return "unknown"
