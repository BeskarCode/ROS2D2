# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Explore's logic: R2 maps a place on his own. Pure (no rclpy): test/test_explore_core.py.

The idea is explore_lite's: go to the edges between the free floor and what is not known yet, the
near and large ones first, until none is left. It only chooses points; map_nav plans the way there
and the navigator drives it with all its safety."""
import math
from dataclasses import dataclass

import cv2
import numpy as np

from r2_nav.grid_map import OCCUPIED_AT, UNKNOWN, GridMap, blocked_mask

CROSS = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], np.uint8)
SQUARE = np.ones((3, 3), np.uint8)
FOOT_M = 0.5          # m round R2 whose unknown floor counts as free: he stands on it
MARGIN_M = 0.7        # m of map there must be round R2
MIN_EDGE_M = 0.6      # m: a shorter edge is a gap between two rays, not a way on
PIECE_M = 2.0         # m: a long edge is looked at in pieces of this size
NEAR_EDGE_M = 1.0     # m from the edge the goal may be: from there the lidar sees past it
MIN_WAY_M = 0.8       # m: a nearer goal would count as reached without moving
BAD_M = 0.5           # m round an edge that was given up: the same edge
SNAP_M = 0.5          # m from R2 to the nearest floor he can plan from
SIZE_GAIN = 0.5       # how much a large edge makes up for being further
TRAIL_M = 0.4         # m between two points of where he has been
PLACE_M = 1.2         # m: the places he goes round once all is seen are this far apart
MIN_PLACE_WAY_M = 1.0 # m: a nearer one is where he is
AGE_STEP_S = 30.0     # s: among places seen about as long ago, the nearest
LOW_KEEP_S = 30.0     # s a low thing stays on the map after the navigator last said it (it says each for 30 s)
EXPLAINED_M = 0.35    # m: a wall this near a low thing is what the sonar heard
STEP_LENGTH = 1.2     # m of real way for each m of the wave (it goes in 4 and 8 directions by turns)


@dataclass(frozen=True)
class Edge:
    goal: tuple       # (x, y) to go to
    centre: tuple     # (x, y) of the edge itself
    size: float       # m
    way: float        # m to the goal


def with_robot(grid, pose, been=(), foot_m=FOOT_M):
    """The map with R2 in it: widened with unknown cells until he, where he has been (Trail) and MARGIN_M
    round them are inside, and the unknown floor he stands on or drove over free. The lidar does not see
    behind him: when he sets off, the map can begin ahead of his own feet, and the way back there would
    have no goal. Walls stay."""
    res = grid.resolution
    at = [((x - grid.origin_x) / res, (y - grid.origin_y) / res) for x, y in [pose[:2], *been]]
    m = MARGIN_M / res
    left, below = (max(0, math.ceil(m - min(p[i] for p in at))) for i in (0, 1))
    right = max(0, math.ceil(max(p[0] for p in at) + m - grid.width))
    above = max(0, math.ceil(max(p[1] for p in at) + m - grid.height))
    cells = np.pad(grid.cells, ((below, above), (left, right)), constant_values=UNKNOWN)
    r = foot_m / res
    for fx, fy in at:
        fx, fy = fx + left, fy + below
        x0, y0 = max(0, math.floor(fx - r)), max(0, math.floor(fy - r))
        part = cells[y0:math.ceil(fy + r) + 1, x0:math.ceil(fx + r) + 1]
        if (part == UNKNOWN).any():
            yy, xx = np.ogrid[:part.shape[0], :part.shape[1]]
            under = (xx + x0 + 0.5 - fx) ** 2 + (yy + y0 + 0.5 - fy) ** 2 <= r ** 2
            part[under & (part == UNKNOWN)] = 0
    return GridMap(cells.shape[1], cells.shape[0], res, grid.origin_x - left * res, grid.origin_y - below * res, cells)


class Trail:
    """Where R2 has been on the map, a point every TRAIL_M."""

    def __init__(self):
        self.points = []

    def clear(self):
        self.points = []

    def add(self, pose):
        if not self.points or math.dist(self.points[-1], pose[:2]) >= TRAIL_M:
            self.points.append((pose[0], pose[1]))


def _wave(free, row, col):
    """Steps from (row, col) to every cell over the free ones, -1 where it does not get."""
    steps = np.full(free.shape, -1, np.int32)
    todo = free.astype(np.uint8)
    front = np.zeros(free.shape, np.uint8)
    front[row, col], steps[row, col], todo[row, col] = 1, 0, 0
    n = 0
    while front.any():
        n += 1
        front = cv2.dilate(front, SQUARE if n % 2 else CROSS) & todo
        steps[front > 0] = n
        todo &= 1 - front
    return steps


def _start_cell(can_be, grid, pose):
    """The cell nearest to R2 (within SNAP_M) where the plan lets him be, or None."""
    cell = grid.to_cell(pose[0], pose[1])
    if cell is None:
        return None
    if can_be[cell]:
        return cell
    rows, cols = np.nonzero(can_be)
    if not len(rows):
        return None
    d2 = (rows - cell[0]) ** 2 + (cols - cell[1]) ** 2
    i = int(np.argmin(d2))
    return (rows[i], cols[i]) if math.sqrt(d2[i]) * grid.resolution <= SNAP_M else None


def edges(grid, pose, plan_radius, bad=(), start=None, radius=None):
    """The edges of the map R2 can get near to, the best one first. bad: centres already given up.
    start and radius: edges further than that from where he set off are left out."""
    res, cells = grid.resolution, grid.cells
    free = ((cells >= 0) & (cells < OCCUPIED_AT)).astype(np.uint8)
    can_be = ~blocked_mask(grid, plan_radius)
    here = _start_cell(can_be, grid, pose)
    if here is None:
        return []
    line = free & cv2.dilate((cells == UNKNOWN).astype(np.uint8), CROSS)
    rows, cols = np.nonzero(line)
    if not len(rows):
        return []
    steps = _wave(can_be, *here)
    reach = steps * res >= MIN_WAY_M
    _, label = cv2.connectedComponents(line, connectivity=8)
    piece = max(1, round(PIECE_M / res))
    _, which = np.unique(np.c_[label[rows, cols], rows // piece, cols // piece], axis=0, return_inverse=True)
    which = which.ravel()
    out = []
    for i in range(int(which.max()) + 1):
        mine = which == i
        size = float(mine.sum()) * res
        if size < MIN_EDGE_M:
            continue
        centre = tuple(float(v) for v in grid.to_world(rows[mine].mean(), cols[mine].mean()))
        if any(math.dist(centre, b) < BAD_M for b in bad):
            continue
        if radius is not None and start is not None and math.dist(centre, start) > radius:
            continue
        near = np.zeros(cells.shape, np.uint8)
        near[rows[mine], cols[mine]] = 1
        for k in range(round(NEAR_EDGE_M / res)):          # over free floor only: never through a wall
            near = cv2.dilate(near, SQUARE if k % 2 else CROSS) & free
        ok = (near > 0) & reach
        if not ok.any():
            continue
        cell = np.unravel_index(int(np.argmin(np.where(ok, steps, np.iinfo(np.int32).max))), steps.shape)
        goal = tuple(float(v) for v in grid.to_world(*cell))
        out.append(Edge(goal, centre, size, float(steps[cell]) * res * STEP_LENGTH))
    return sorted(out, key=lambda e: e.way - SIZE_GAIN * e.size)


def places(grid, pose, plan_radius, visits, now, start=None, radius=None):
    """Everything seen: where to go now, [(x, y, seconds since he was near, m of way), ...], the longest ago
    first. One place per PLACE_M square, the most open of it. visits: [(x, y, t), ...]."""
    res = grid.resolution
    can_be = ~blocked_mask(grid, plan_radius)
    here = _start_cell(can_be, grid, pose)
    if here is None:
        return []
    steps = _wave(can_be, *here)
    room = cv2.distanceTransform(np.pad(can_be.astype(np.uint8), 1), cv2.DIST_L2, 3)[1:-1, 1:-1]
    room[steps * res < MIN_PLACE_WAY_M] = 0
    side, out = max(1, round(PLACE_M / res)), []
    for r0 in range(0, grid.height, side):
        for c0 in range(0, grid.width, side):
            part = room[r0:r0 + side, c0:c0 + side]
            r, c = np.unravel_index(int(np.argmax(part)), part.shape)
            if part[r, c] <= 0:
                continue
            x, y = (float(v) for v in grid.to_world(r0 + r, c0 + c))
            if radius is not None and start is not None and math.dist((x, y), start) > radius:
                continue
            last = max((t for vx, vy, t in visits if math.dist((vx, vy), (x, y)) <= PLACE_M), default=-math.inf)
            out.append((x, y, now - last, float(steps[r0 + r, c0 + c]) * res * STEP_LENGTH))
    return sorted(out, key=lambda p: (-min(p[2], 1e6) // AGE_STEP_S, p[3]))


class LowThings:
    """What the distance sensors found and the lidar cannot see (a low box), on the map, so the plan
    goes round it. Each for LOW_KEEP_S after it was last said: someone walking past is one too, and kept for
    the whole run they shut R2 in a corner (2026-12-30: 3 places left to go to, of 33)."""

    def __init__(self, cell_m=0.10):
        self.cell = cell_m
        self.seen = {}           # cell -> (the first point seen in it, when it was last said)

    def clear(self):
        self.seen.clear()

    def add(self, now, points):
        """points: (x, y) on the map. True when any of them is new."""
        before = len(self.seen)
        for x, y in points:
            if math.isfinite(x) and math.isfinite(y):
                k = (math.floor(x / self.cell), math.floor(y / self.cell))
                self.seen[k] = (self.seen[k][0] if k in self.seen else (x, y), now)
        return len(self.seen) > before

    def overlay(self, now, grid):
        """The map with them as walls (the same one when there are none). Not those near a wall the map
        has: a sonar's cone is wide and hears the wall beside the one the lidar sees."""
        self.seen = {k: v for k, v in self.seen.items() if now - v[1] <= LOW_KEEP_S}
        at = [c for c in (grid.to_cell(*p) for p, _t in self.seen.values()) if c is not None]
        if not at:
            return grid
        rows, cols = np.array(at).T
        alone = ~blocked_mask(grid, EXPLAINED_M, unknown_blocked=False)[rows, cols]
        if not alone.any():
            return grid
        cells = grid.cells.copy()
        cells[rows[alone], cols[alone]] = 100
        return GridMap(grid.width, grid.height, grid.resolution, grid.origin_x, grid.origin_y, cells)


MAP_WAIT_S = 45.0       # s for a map newer than the arrival (a Pi 4 makes one every 20 s)
GAVE_UP_WAIT_S = 5.0    # s for a newer map after an edge that could not be reached
STILL_S = 25.0          # s without STILL_M of progress: the goal is given up
STILL_M = 0.15
GOAL_MAX_S = 120.0      # s for one goal
RETRY_EDGE_S = 180.0    # s an edge given up is left alone: it may have been someone in the way
BACK_TRIES = 3          # times he sets off for the start before he stays where he is
LOST_S = 30.0           # s without a map or a pose: stopped
MAP_OLD_S = 60.0        # s without a new map: slam_toolbox is not working, no goals on the old one
SAME_EDGE_M = 0.3       # m: an edge still there after going to it
AT_START_M = 0.5        # m from where he set off: he is back
EMPTY_LOOKS = 2         # looks without an edge, on different maps, that mean there is none left
RESULTS = ("arrived", "gave up")


@dataclass
class ExploreOut:
    goal: tuple | None = None     # a new goal (x, y) to send, once
    frame: str = "map"            # the frame it goes in: odom until R2 is localized
    state: str = "waiting"        # waiting, exploring, strolling, returning, done, stopped
    why: str = ""
    save: bool = False            # save the map now, once
    withdraw: bool = False        # the goal out now no longer holds: nobody may drive to it


class Explorer:
    """The run: an edge, a newer map, the next edge... With none left he saves the map and goes on round the
    places he has not been to for longest, until he is switched off or the time is up (a new edge goes
    first); with go_back he goes back to the start instead, and stops there.
    cfg: plan_radius (nav.yaml map) and the explore block (radius, max_minutes, go_back), read live."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.start(0.0)

    def start(self, now):
        self.t0, self.start_at = now, None
        self.state, self.why = "waiting", "waiting for the map"
        self.bad, self.goals, self.dropped = [], 0, 0      # bad: (centre, when it was given up)
        self.seen_t = now             # when there was last a map and a pose
        self.goal = self.edge = None  # the goal out now and its edge (None: the way back)
        self.goal_t = self.moved_t = now
        self.moved_at = None
        self.wait = None              # (maps received then, until): for a newer map before looking again
        self.last_edge = None         # the edge he arrived at, to see whether it is still there
        self.empty = 0
        self.back_tries = 0
        self.visits = []              # (x, y, t): where he has been and when, for the places to go round
        self.saved = False            # the map with everything seen, once
        self.ended = ""               # why there is nothing more to explore
        self.maps_n, self.maps_t = None, now       # the last map and when it came

    def cancel(self, why):
        self.state, self.why, self.goal = "stopped", why, None

    def seconds(self, now):
        return now - self.t0

    def step(self, now, pose, loc_ok, grid, maps, nav, slam="mapping", slam_on=True):
        """One look at how it goes (_step). A goal dropped without another in its place is withdrawn: else
        map_nav and the navigator go on to it, the run over or not (a door that opens a minute later)."""
        goal, ended = self.goal, self.state in ("done", "stopped")
        out = self._step(now, pose, loc_ok, grid, maps, nav, slam, slam_on)
        if self.goal is None:
            out.withdraw = (goal is not None and nav[0] != "arrived") or (not ended and self.state in ("done", "stopped"))
        return out

    def _step(self, now, pose, loc_ok, grid, maps, nav, slam, slam_on):
        """pose: (x, y, th) on the map, or None. grid: the map, or what gives it (only called to look). maps: how many have come. nav: ("busy" | "arrived" |
        "gave up", why) of the last goal given. slam_on: its map -> odom keeps coming."""
        if self.state in ("done", "stopped"):
            return self._out()
        if slam != "mapping":
            self.cancel("Explore needs the map being built: start with slam:=mapping")
            return self._out()
        if pose is None or grid is None:
            if now - self.seen_t >= LOST_S:
                self.cancel("no map" if grid is None else "R2 does not know where he is on the map")
            return self._out()
        self.seen_t = now
        if self.start_at is None:
            self.start_at = (pose[0], pose[1])
        self._been(now, pose)
        if maps != self.maps_n:
            self.maps_n, self.maps_t = maps, now
        frame = "map" if loc_ok else "odom"
        if self.goal is not None:
            self._watch(now, pose, maps, nav)
            if self.goal is not None or self.state == "done":
                return self._ended_out()
        if self.state != "returning" and now - self.t0 >= self.cfg["max_minutes"] * 60:
            return self._finish(now, pose, frame, "time limit")
        # only what does not match the map (he turned to where it has nothing yet) is no reason to wait:
        # slam_toolbox adds it as he moves, standing still he would stay lost for good (2026-12-30)
        blind = "slam_toolbox says nothing" if not slam_on else "no new map" if now - self.maps_t >= MAP_OLD_S else ""
        if blind and self.state != "returning":
            self.why = f"{blind}: waiting, no goals meanwhile"
            return self._out()
        if self.wait is not None:
            if maps <= self.wait[0] and now < self.wait[1]:
                return self._out()
            self.wait = None
        if self.state == "returning":
            return self._give(now, pose, self.start_at, frame)
        return self._look(now, pose, grid, maps, frame)

    def _watch(self, now, pose, maps, nav):
        """The goal out now: reached, given up, or no longer getting nearer."""
        if self.moved_at is None or math.dist(self.moved_at, pose[:2]) >= STILL_M:
            self.moved_at, self.moved_t = (pose[0], pose[1]), now
        result, why = nav if nav[0] in RESULTS else (None, "")
        if result is None and now - self.moved_t >= STILL_S:
            result, why = "gave up", "not getting any nearer"
        if result is None and now - self.goal_t >= GOAL_MAX_S:
            result, why = "gave up", "taking too long"
        late = self.state in ("exploring", "strolling") and now - self.t0 >= self.cfg["max_minutes"] * 60
        if result is None and not late:
            return
        edge, self.goal = self.edge, None
        if self.state == "returning":
            self.back_tries += 1
            if result != "arrived" and self.back_tries < BACK_TRIES:      # someone in the way, a door half shut
                self.wait = (maps, now + GAVE_UP_WAIT_S)
                self.why = f"{self.ended}: trying to go back again ({why})"
                return
            self.state = "done"
            self.why = self.ended + (": back at the start" if result == "arrived"
                                     else f": stayed here, the start could not be reached ({why})")
            return
        if late:
            return
        if edge is None:                          # a place to go round: no newer map to wait for
            if result != "arrived":
                self.visits.append((*self.last_goal, now))         # left for later
                self.wait = (maps, now + GAVE_UP_WAIT_S)
                self.why = f"left a place ({why or 'gave up'}): another one"
            return
        if result == "arrived":
            self.last_edge = edge
            self.wait = (maps, now + MAP_WAIT_S)
            self.why = "waiting for a newer map"
        else:
            self._drop(now, edge)
            self.wait = (maps, now + GAVE_UP_WAIT_S)
            self.why = f"left an edge ({why or 'gave up'}): waiting for a newer map"

    def _been(self, now, pose):
        if self.visits and math.dist(self.visits[-1][:2], pose[:2]) < TRAIL_M:
            self.visits[-1] = (*self.visits[-1][:2], now)
        else:
            self.visits.append((pose[0], pose[1], now))

    def _drop(self, now, edge):
        self.bad.append((edge.centre, now))
        self.dropped += 1

    def _look(self, now, pose, grid, maps, frame):
        grid = grid() if callable(grid) else grid
        self.bad = [b for b in self.bad if now - b[1] < RETRY_EDGE_S or self.cfg["go_back"]]
        got = self._edges(grid, pose)
        if self.last_edge is not None:
            last, self.last_edge = self.last_edge, None
            if any(math.dist(e.centre, last.centre) < SAME_EDGE_M for e in got):
                self._drop(now, last)                  # he went there and it is still an edge: nothing to win
                got = self._edges(grid, pose)
        if not got:
            self.empty += 1
            if self.empty >= EMPTY_LOOKS:
                if self.cfg["go_back"]:
                    return self._finish(now, pose, frame, "everything he can reach is on the map")
                return self._stroll(now, pose, grid, maps, frame)
            self.wait = (maps, now + MAP_WAIT_S)
            self.why = "no edges left: looking again on a newer map"
            return self._out()
        self.empty = 0
        self.edge = got[0]
        self.goals += 1
        self.state, self.why = "exploring", f"going to an edge {got[0].way:.1f} m away, {len(got)} left"
        return self._give(now, pose, got[0].goal, frame)

    def _stroll(self, now, pose, grid, maps, frame):
        """All seen: on to where he has not been for longest."""
        got = places(grid, pose, self.cfg["plan_radius"], self.visits, now, self.start_at, self.cfg["radius"])
        self.state, save, self.saved = "strolling", not self.saved, True
        if not got:
            self.wait = (maps, now + GAVE_UP_WAIT_S)
            self.why = "all seen, and nowhere else he can get to from here"
            return ExploreOut(None, "map", self.state, self.why, save=save)
        self.edge, self.goals = None, self.goals + 1
        self.why = f"all seen: going to a place {got[0][3]:.1f} m away he has not been to lately"
        out = self._give(now, pose, got[0][:2], frame)
        out.save = save
        return out

    def _edges(self, grid, pose):
        return edges(grid, pose, self.cfg["plan_radius"], [b[0] for b in self.bad], self.start_at, self.cfg["radius"])

    def _finish(self, now, pose, frame, why):
        self.ended = why
        if self.cfg["go_back"] and math.dist(pose[:2], self.start_at) > AT_START_M:
            self.state, self.why, self.edge = "returning", f"{why}: going back to the start", None
            return self._give(now, pose, self.start_at, frame)
        self.state, self.why = "done", why
        return self._ended_out()

    def _give(self, now, pose, goal, frame):
        self.last_goal = goal
        self.goal, self.goal_t, self.moved_t, self.moved_at = goal, now, now, (pose[0], pose[1])
        return ExploreOut(goal, frame, self.state, self.why)

    def _ended_out(self):
        return ExploreOut(None, "map", self.state, self.why, save=self.state == "done")

    def _out(self):
        return ExploreOut(None, "map", self.state, self.why)


NO_PATH_S = 6.0        # s map_nav may go on finding no way (it tries again every 5 s on a Pi 4)
NOT_TAKEN_S = 3.0      # s for map_nav to take a goal
ODOM_SETTLE_S = 1.5    # s before the navigator's "arrived" can be about this goal and not the last one
AT_WORK = ("following", "no path", "lost", "fallback")


class GoalWatch:
    """How the goal given is going, from what map_nav (goals on the map) or the navigator (goals in
    odom) say: their last word about the goal before is not about this one."""

    def __init__(self):
        self.sent(0.0, "map")

    def sent(self, now, frame):
        self.t, self.frame, self.taken, self.no_path_t = now, frame, False, None
        self.nav = None           # the navigator's word on this goal: it says it once, then it is idle

    def on_nav(self, now, state):
        """Every /nav/state."""
        if self.nav is None and state in RESULTS and now - self.t >= ODOM_SETTLE_S:
            self.nav = state

    def look(self, now, plan, plan_why):
        """plan, plan_why: /map_nav/state's state and goal_why."""
        if self.frame == "odom":
            return (self.nav, "") if self.nav is not None else ("busy", "")
        self.taken = self.taken or plan in AT_WORK
        self.no_path_t = None if plan != "no path" else self.no_path_t if self.no_path_t is not None else now
        if self.no_path_t is not None and now - self.no_path_t >= NO_PATH_S:
            return "gave up", plan_why
        if plan != "idle" or not (self.taken or now - self.t >= NOT_TAKEN_S):
            return "busy", ""
        return ("arrived", "") if plan_why == "arrived" and self.taken else ("gave up", plan_why)
