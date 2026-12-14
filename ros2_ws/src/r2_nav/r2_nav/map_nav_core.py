# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""map_nav's logic (light tier): A* on the map, a carrot along the plan, the route of Patrol and what
to say about it. Pure (no rclpy): test/test_map_nav_core.py. map_nav_node turns the carrot into an
odom goal (/nav/path_goal); the navigator drives, with its own safety, and says how it went
(/nav/state: "arrived" or "gave up" on the plan's goal).

Everything here is in the map frame (metres). MapNav is on only in Go to a point with a goal on the
map, or in Patrol with a route, with the autonomous mode on.
"""
import math
from dataclasses import dataclass, field

from r2_nav.astar import nearest_free, path_length, plan_path
from r2_nav.grid_map import UNKNOWN, blocked_mask
from r2_nav.route_core import Patrol

STATES = ("off", "idle", "following", "no path", "lost", "fallback", "route done")
START_SNAP_M = 0.5        # plan_path's snaps (its defaults), used again to say why there is no path
GOAL_SNAP_M = 0.25
ARRIVED_NEAR_M = 0.6      # an "arrived" counts only this close to the end of the plan (a late one is another goal's),
ARRIVED_MARGIN_M = 0.2    # ...or goal_tolerance + this, when the navigator's tolerance is wider
OUTSIDE_MAP = "R2 is outside the map"
AGAINST_WALL = "R2 is against a wall: nowhere free to start from"
START_BLOCKED = "R2 is too close to a wall (or off the map): moving away first"
ODOM_GOAL = "replaced by an odom goal"
MAP_GROWING = "not localized yet: the map is still growing"


@dataclass
class MapNavOut:
    target: tuple | None          # where the navigator should head now (map), or None: no goal from the plan
    remaining: float              # m of path still to go
    final: bool                   # target is the end of the path (only then can the navigator arrive)
    path: list = field(default_factory=list)   # the plan, [(x, y), ...] (map)
    state: str = "off"
    why: str = ""
    route_i: int | None = None    # Patrol: the route point it is heading for


def follow_carrot(points, s_prog, pose_xy, lookahead, window):
    """A carrot that keeps to the stretch of path R2 is on: the pose is projected only on the path
    between s_prog (m along the path already reached) and s_prog + window, never behind s_prog,
    so a path that doubles back cannot pull it onto a later leg.

    Returns (target, remaining, final, s, off): s = the new progress (m along), off = how far the pose
    is from the path there. final: the end is within lookahead (target is then the last point)."""
    pts = [(float(x), float(y)) for x, y in points]
    px, py = float(pose_xy[0]), float(pose_xy[1])
    total = path_length(pts)
    if len(pts) == 1:
        return pts[0], math.hypot(pts[0][0] - px, pts[0][1] - py), True, 0.0, math.hypot(pts[0][0] - px, pts[0][1] - py)
    s_prog = min(max(0.0, s_prog), total)
    best = (math.inf, s_prog)
    start = 0.0
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        seg = math.hypot(bx - ax, by - ay)
        end = start + seg
        if start > s_prog + window:
            break
        if end >= s_prog and seg > 0:
            t_min = max(0.0, (s_prog - start) / seg)
            t_max = min(1.0, (s_prog + window - start) / seg)
            t = ((px - ax) * (bx - ax) + (py - ay) * (by - ay)) / (seg * seg)
            t = min(t_max, max(t_min, t))
            d = math.hypot(ax + t * (bx - ax) - px, ay + t * (by - ay) - py)
            if d < best[0]:
                best = (d, start + t * seg)
        start = end
    off, s = best
    if not math.isfinite(off):     # every segment has zero length: the path is one point
        off = math.hypot(pts[-1][0] - px, pts[-1][1] - py)
    remaining = max(0.0, total - s)
    if remaining <= lookahead:
        return pts[-1], remaining, True, s, off
    return _point_at(pts, s + lookahead), remaining, False, s, off


def _point_at(pts, s):
    """The point s metres along the polyline."""
    start = 0.0
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        seg = math.hypot(bx - ax, by - ay)
        if seg > 0 and start + seg >= s:
            f = (s - start) / seg
            return (ax + f * (bx - ax), ay + f * (by - ay))
        start += seg
    return pts[-1]


def no_path_reason(grid, blocked, start_xy, goal_xy):
    """Why plan_path found nothing, from the grid and the mask it planned on."""
    g = grid.to_cell(*goal_xy)
    if g is None:
        return "goal outside the map"
    if nearest_free(blocked, g, int(math.ceil(GOAL_SNAP_M / grid.resolution - 1e-9))) is None:
        if grid.cells[g] == UNKNOWN:
            return "goal in unknown space"
        return "goal blocked (against a wall)"
    s = grid.to_cell(*start_xy)
    if s is None:
        return OUTSIDE_MAP
    if nearest_free(blocked, s, int(math.ceil(START_SNAP_M / grid.resolution - 1e-9))) is None:
        return AGAINST_WALL
    return "no route through"


class MapNav:
    def __init__(self, cfg, backend="light", mapping=False):
        """cfg: nav.yaml's map block with replan_s and downsample already numbers (nav_settings), and
        the navigator's goal_tolerance (0.25 when missing). mapping: slam is building the map now (a
        low match then means the map is still growing, and is said so)."""
        self.cfg = cfg
        self.mapping = bool(mapping)
        self.arrived_near = max(ARRIVED_NEAR_M, cfg.get("goal_tolerance", 0.25) + ARRIVED_MARGIN_M)
        self.backend = backend
        self.grid = None          # the map, downsampled
        self.blocked = None
        self.mode, self.auto = None, False
        self.goal = None          # Go to a point: (x, y) on the map
        self.dropped = ""         # why the last goal was dropped (said while there is none)
        self.patrol = Patrol()
        self.path = None          # the plan, for plan_target
        self.plan_target = None
        self.plan_t = None
        self.plan_note = ""       # "goal moved X cm to free space"
        self.no_path = None       # (target, why) of the last plan that found nothing
        self.s = 0.0              # progress along the path (m)
        self.plans = 0            # A* runs (the tests count them)
        self.lost_since = None
        self.start_blocked_since = None   # R2 itself too close to a wall to plan from, since
        self.nav_prev = None      # the navigator's last state, to see "arrived" / "gave up" once each
        self.pending = None       # an "arrived" / "gave up" on the plan's goal not handled yet
        self.last_out = None

    # ---------- inputs ----------
    def on_map(self, grid):
        ds = int(self.cfg["downsample"])
        self.grid = grid.downsample(ds) if ds > 1 else grid
        self.blocked = blocked_mask(self.grid, self.cfg["plan_radius"])
        self.plan_t = None        # plan again on the new map

    def clear_map(self):
        """The map cannot be used (the node refused it): no plan until a good one comes."""
        self.grid, self.blocked = None, None
        self._forget_plan()

    def on_goal(self, now, x, y):
        self.goal = (float(x), float(y))
        self.dropped = ""
        self.pending = None
        self._forget_plan()

    def on_cancel(self):
        """/nav/cancel: forget the goal (the navigator also keeps the plan's goals out)."""
        if self.goal is not None:
            self.goal = None
            self.dropped = "cancelled"
        self.pending = None

    def on_odom_goal(self):
        """A /nav/goal in odom (the console sends one while R2 is not localized): the user's latest
        goal is that one, so the map goal is dropped, never followed again once localized."""
        if self.goal is not None:
            self.goal = None
            self.dropped = ODOM_GOAL
            self.pending = None
            self._forget_plan()

    def on_route(self, points):
        self.patrol.set(points)
        self.pending = None
        self._forget_plan()

    def on_mode(self, mode, auto):
        if (mode, bool(auto)) != (self.mode, self.auto):
            self.pending = None
            self.lost_since = None
            self.patrol.fails = 0     # a route that ended ("route done") is tried again
            self._forget_plan()
        self.mode, self.auto = mode, bool(auto)

    def on_nav_state(self, state, goal_source="map"):
        """The navigator's /nav/state. A change into "arrived" or "gave up" while its goal came from
        the plan is one event (the state stays "gave up" until a new goal: that is the same one)."""
        if state != self.nav_prev and state in ("arrived", "gave up") and goal_source == "map":
            self.pending = state
        self.nav_prev = state

    def _forget_plan(self):
        self.path, self.plan_target, self.plan_t, self.no_path = None, None, None, None
        self.plan_note, self.s = "", 0.0
        self.start_blocked_since = None

    # ---------- the tick ----------
    def step(self, now, pose_map, loc, loc_why=""):
        out = self._step(now, pose_map, loc, loc_why)
        self.last_out = out
        return out

    def _out(self, state, why, target=None, remaining=0.0, final=False):
        route_i = self.patrol.i if self.mode == "patrol" and self.patrol.points else None
        return MapNavOut(target, remaining, final, list(self.path or []), state, why, route_i)

    def _step(self, now, pose_map, loc, loc_why):
        if self.grid is None:
            return self._out("idle", "waiting for the map")
        if self.mode not in ("goto", "patrol") or not self.auto:
            self.lost_since = None
            return self._out("off", "" if self.auto else "autonomous mode is off")
        self._handle_nav_event(pose_map)
        if self.mode == "goto" and self.goal is None:
            self.lost_since = None
            return self._out("idle", self.dropped or "no goal on the map")
        if self.mode == "patrol" and not self.patrol.points:
            self.lost_since = None
            return self._out("idle", "no route")
        if loc != "ok" or pose_map is None:
            return self._lost(now, loc, loc_why)
        self.lost_since = None
        return self._follow(now, pose_map)

    def _handle_nav_event(self, pose_map):
        event, self.pending = self.pending, None
        last = self.last_out
        if event is None or last is None or last.target is None:
            return                               # not ours: no plan goal was out
        if event == "arrived":
            end = self.path[-1] if self.path else None
            if end is None or pose_map is None or \
                    math.hypot(pose_map[0] - end[0], pose_map[1] - end[1]) > self.arrived_near:
                return                           # a late word about another goal
        if self.mode == "goto":
            self.goal, self.dropped = None, ("arrived" if event == "arrived" else "gave up")
        else:
            self.patrol.after(event)             # "gave up" on a carrot or the point: skip it
        self._forget_plan()

    def _lost(self, now, loc, loc_why):
        if self.lost_since is None:
            self.lost_since = now
        lost_for = now - self.lost_since
        if self.mapping:                         # the match is against a map that is still being built
            why = MAP_GROWING
        elif loc == "lost":
            why = loc_why or "lost on the map"
        else:                                    # "unknown" (or no pose yet): the same hold, said as it is
            why = "not localized yet" + (f" ({loc_why})" if loc_why else "")
        if lost_for >= self.cfg["fallback_s"]:
            if self.mode == "goto":
                self.goal, self.dropped = None, "gave up: lost on the map"
                self._forget_plan()
                return self._out("idle", self.dropped)
            return self._out("fallback", f"{why}: wandering until it finds itself")
        if self.mode == "patrol":
            return self._out("lost", f"{why}: wandering meanwhile")
        return self._out("lost", f"{why}: waiting to find itself")

    def _target(self):
        return self.goal if self.mode == "goto" else self.patrol.current()

    def _follow(self, now, pose):
        # Patrol: a point it cannot plan to is skipped, so at most one pass through the route
        for _ in range(max(1, len(self.patrol.points))):
            target = self._target()
            if target is None:
                return self._out("route done", "no point of the route could be reached")
            if self._needs_plan(now, target, pose):
                self._plan(now, target, pose)
            if self.path is not None:
                break
            if self.no_path[1] in (OUTSIDE_MAP, AGAINST_WALL):
                return self._start_blocked(now)  # R2's fault, not the point's: no skipping
            if self.mode == "goto":
                return self._out("no path", self.no_path[1])
            self.patrol.after("gave up")
            self._forget_plan()
        else:
            return self._out("route done", "no point of the route could be reached")
        cfg = self.cfg
        window = cfg["lookahead"] + cfg["off_path_m"]
        tgt, remaining, final, s, off = follow_carrot(self.path, self.s, pose[:2], cfg["lookahead"], window)
        if off > cfg["off_path_m"]:
            self._plan(now, target, pose)        # off the path: a new one from here
            if self.path is None:
                if self.no_path[1] in (OUTSIDE_MAP, AGAINST_WALL):
                    return self._start_blocked(now)
                if self.mode == "goto":
                    return self._out("no path", self.no_path[1])
                self.patrol.after("gave up")     # Patrol: on to the next point
                self._forget_plan()
                return self._follow(now, pose)
            tgt, remaining, final, s, off = follow_carrot(self.path, 0.0, pose[:2], cfg["lookahead"], window)
        self.s = s
        self.start_blocked_since = None
        why = f"following the plan, {remaining:.2f} m to go"
        if self.plan_note:
            why += f" ({self.plan_note})"
        return self._out("following", why, tgt, remaining, final)

    def _start_blocked(self, now):
        """R2 itself cannot plan from where it is: no target (in Patrol the navigator wanders and moves
        it away); Go to a point keeps the goal and gives up after fallback_s, like lost."""
        if self.start_blocked_since is None:
            self.start_blocked_since = now
        if self.mode == "goto" and now - self.start_blocked_since >= self.cfg["fallback_s"]:
            self.goal, self.dropped = None, "gave up: R2 is too close to a wall (or off the map)"
            self._forget_plan()
            return self._out("idle", self.dropped)
        return self._out("no path", START_BLOCKED)

    def _needs_plan(self, now, target, pose):
        if target != self.plan_target:
            return True
        if self.no_path is not None and self.no_path[0] == target:
            if self.no_path[1] in (OUTSIDE_MAP, AGAINST_WALL):
                return True                      # cheap (A* does not start): try every tick, R2 may be free
            return self.plan_t is None or now - self.plan_t >= self.cfg["replan_s"]   # try again now and then
        return self.path is None or self.plan_t is None or now - self.plan_t >= self.cfg["replan_s"]

    def _plan(self, now, target, pose):
        self.plans += 1
        path = plan_path(self.grid, self.blocked, pose[:2], target, START_SNAP_M, GOAL_SNAP_M)
        self.plan_target, self.plan_t, self.s = target, now, 0.0
        if path is None:
            self.path, self.plan_note = None, ""
            self.no_path = (target, no_path_reason(self.grid, self.blocked, pose[:2], target))
            return
        self.path, self.no_path = path, None
        moved = math.hypot(path[-1][0] - target[0], path[-1][1] - target[1])
        self.plan_note = f"goal moved {moved * 100:.0f} cm to free space" if moved > self.grid.resolution else ""
