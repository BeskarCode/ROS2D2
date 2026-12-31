# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Patrol route and map files. No ROS here: test/test_route_core.py.

A route is a list of points (map frame, metres) gone round in a loop with the Go to a point logic.
A point it cannot reach (the navigator gives up) is skipped; when it reaches none in a row it
stops. Routes live next to the map: <maps dir>/<name>.route.json, as [[x, y], ...].
"""

import json
import math
import os
import tempfile

import numpy as np

from r2_nav.grid_map import GridMap
from r2_nav.slam_plan import MAPS_DIR, map_base, map_name_ok  # noqa: F401  (re-exported, one rule)
from r2_nav.slam_plan import remove_start, write_start

MAX_ROUTE = 50

# serialize_map writes <base>.posegraph and <base>.data (not save_map: that needs nav2_map_server)
SERIALIZE_SERVICE = "/slam_toolbox/serialize_map"
SERIALIZE_TYPE = "slam_toolbox/srv/SerializePoseGraph"   # request: filename (str, no extension); response: result (int)
SERIALIZE_OK = 0                                          # 255 = RESULT_FAILED_TO_WRITE_FILE


def parse_route(text):
    """[(x, y), ...] from JSON, or None when it is not a list of at most MAX_ROUTE [x, y]."""
    try:
        data = json.loads(text)
    except ValueError:
        return None
    if not isinstance(data, list) or len(data) > MAX_ROUTE:
        return None
    out = []
    for p in data:
        if not isinstance(p, list) or len(p) != 2:
            return None
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in p):
            return None
        out.append((float(p[0]), float(p[1])))
    return out


class Patrol:
    def __init__(self):
        self.points = []
        self._i = 0
        self.fails = 0          # points given up on in a row

    @property
    def i(self):
        return self._i

    def set(self, points):
        self.points = list(points)
        self._i, self.fails = 0, 0

    def current(self):
        """The point it is heading for, or None (no route, or none reachable)."""
        if not self.points or self.fails >= len(self.points):
            return None
        return self.points[self._i]

    def after(self, state):
        """The navigator's state after a step: on "arrived" or "gave up", the next point."""
        if not self.points:
            return None
        if state == "arrived":
            self.fails = 0
        elif state == "gave up":
            self.fails += 1
        else:
            return self.current()
        self._i = (self._i + 1) % len(self.points)
        return self.current()


class MapStart:
    """Where R2 was on the map when mapping began: the first valid map pose seen while slam maps (on the
    droid about (0, 0, 0), the odometry starts at 0; in the simulator the room's start). Saved next to
    the map, so localizing on it starts R2 there (slam_plan's map_start_pose)."""

    def __init__(self, slam):
        self.slam = slam
        self.pose = None

    def see(self, pose):
        if self.slam == "mapping" and self.pose is None and pose is not None \
                and all(math.isfinite(v) for v in pose):
            self.pose = tuple(float(v) for v in pose)

    def save(self, name, maps_dir=MAPS_DIR):
        """With the map saved as name. Localizing: the map's own start stays. Mapping with no pose yet:
        no start (an old one would be another map's). Saved while localizing under a new name it has no
        start file: it localizes at the origin (right on the droid, whose odometry starts at 0)."""
        if self.slam != "mapping":
            return
        base = map_base(name, maps_dir)
        if self.pose is None:
            remove_start(base)
        else:
            write_start(base, self.pose)


def list_maps(maps_dir=MAPS_DIR):
    """Sorted names of the maps that have both files serialize_map writes."""
    try:
        files = set(os.listdir(maps_dir))
    except OSError:
        return []
    return sorted(f[:-len(".posegraph")] for f in files
                  if f.endswith(".posegraph") and f[:-len(".posegraph")] + ".data" in files
                  and map_name_ok(f[:-len(".posegraph")]))


def _grid_path(name, maps_dir):
    return map_base(name, maps_dir) + ".grid.npz"


def save_grid(name, grid, maps_dir=MAPS_DIR):
    """The map as it was when saved, for the locate node: while localizing, slam_toolbox's /map also carries
    what the lidar sees now, drawn wherever it believes R2 is. grid None: no file (an old one is another map's)."""
    path = _grid_path(name, maps_dir)
    if grid is None:
        if os.path.exists(path):
            os.remove(path)
        return
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".grid-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            np.savez_compressed(f, cells=grid.cells, info=np.array([grid.resolution, grid.origin_x, grid.origin_y]))
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def load_grid(name, maps_dir=MAPS_DIR):
    """The GridMap saved with map <name>, or None."""
    if not map_name_ok(name):
        return None
    try:
        with np.load(_grid_path(name, maps_dir), allow_pickle=False) as z:
            cells, (res, ox, oy) = z["cells"], z["info"]
            return GridMap.from_fields(cells.shape[1], cells.shape[0], res, ox, oy, cells)
    except Exception:                      # noqa: BLE001 - none, or a broken file: slam_toolbox's /map is used
        return None


def _route_path(name, maps_dir):
    return map_base(name, maps_dir) + ".route.json"


def load_route(name, maps_dir=MAPS_DIR):
    """The saved route of map <name>; [] when there is none or the file is not a valid route."""
    try:
        with open(_route_path(name, maps_dir), encoding="utf-8") as f:
            return parse_route(f.read()) or []
    except OSError:
        return []


def save_route(name, points, maps_dir=MAPS_DIR):
    """Write the route in one go (never half a file)."""
    path = _route_path(name, maps_dir)
    folder = os.path.dirname(path)
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".route-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump([[float(x), float(y)] for x, y in points], f)
            f.write("\n")
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def keep_route(slam, name, points, maps_dir=MAPS_DIR):
    """A new route while localizing on the saved map <name> is saved with it at once (Save as is
    for mapping only, so nothing else would write it). Returns what to say, or None when it stays in
    memory only (mapping: Save as writes it; no map)."""
    if slam != "localize" or not map_name_ok(name):
        return None
    try:
        save_route(name, points, maps_dir)
    except OSError as e:
        return f"route not saved with {name}: {e.strerror or e}"
    return f"route saved with {name}"
