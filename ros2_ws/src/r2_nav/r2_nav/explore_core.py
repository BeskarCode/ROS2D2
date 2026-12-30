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
STEP_LENGTH = 1.2     # m of real way for each m of the wave (it goes in 4 and 8 directions by turns)


@dataclass(frozen=True)
class Edge:
    goal: tuple       # (x, y) to go to
    centre: tuple     # (x, y) of the edge itself
    size: float       # m
    way: float        # m to the goal


def with_robot(grid, pose, foot_m=FOOT_M):
    """The map with R2 in it: widened with unknown cells until he and MARGIN_M round him are inside,
    and the unknown floor he stands on free. The lidar does not see behind him: when he sets off,
    the map can begin ahead of his own feet. Walls stay."""
    res = grid.resolution
    fx, fy = (pose[0] - grid.origin_x) / res, (pose[1] - grid.origin_y) / res
    m = MARGIN_M / res
    left, below = max(0, math.ceil(m - fx)), max(0, math.ceil(m - fy))
    right, above = max(0, math.ceil(fx + m - grid.width)), max(0, math.ceil(fy + m - grid.height))
    cells = np.pad(grid.cells, ((below, above), (left, right)), constant_values=UNKNOWN)
    yy, xx = np.ogrid[:cells.shape[0], :cells.shape[1]]
    under = (xx + 0.5 - fx - left) ** 2 + (yy + 0.5 - fy - below) ** 2 <= (foot_m / res) ** 2
    cells[under & (cells == UNKNOWN)] = 0
    return GridMap(cells.shape[1], cells.shape[0], res, grid.origin_x - left * res, grid.origin_y - below * res, cells)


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


class LowThings:
    """What the distance sensors found and the lidar cannot see (a low box), on the map: it stays for
    the whole run, so the plan goes round it."""

    def __init__(self, cell_m=0.10):
        self.cell = cell_m
        self.seen = {}           # cell -> the first point seen in it

    def clear(self):
        self.seen.clear()

    def add(self, points):
        """points: (x, y) on the map. True when any of them is new."""
        before = len(self.seen)
        for x, y in points:
            if math.isfinite(x) and math.isfinite(y):
                self.seen.setdefault((math.floor(x / self.cell), math.floor(y / self.cell)), (x, y))
        return len(self.seen) > before

    def overlay(self, grid):
        """The map with them as walls (the same one when there are none)."""
        if not self.seen:
            return grid
        cells = grid.cells.copy()
        for x, y in self.seen.values():
            at = grid.to_cell(x, y)
            if at is not None:
                cells[at] = 100
        return GridMap(grid.width, grid.height, grid.resolution, grid.origin_x, grid.origin_y, cells)
