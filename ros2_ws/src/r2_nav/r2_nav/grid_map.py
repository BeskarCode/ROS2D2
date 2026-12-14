"""Occupancy grid core: cell/world conversion, downsampling and inflation.

Pure module (numpy only, no rclpy). Cells follow OccupancyGrid.data:
row-major, row 0 at the map origin, values -1 unknown, 0..100 occupancy.
"""
import math
from dataclasses import dataclass

import numpy as np

OCCUPIED_AT = 65
FREE_BELOW = 25
UNKNOWN = -1


@dataclass(frozen=True, eq=False)
class GridMap:
    width: int
    height: int
    resolution: float
    origin_x: float
    origin_y: float
    cells: np.ndarray  # int8, shape (height, width)

    @classmethod
    def from_fields(cls, width, height, resolution, origin_x, origin_y, data):
        cells = np.asarray(data, dtype=np.int8).reshape(height, width)
        return cls(int(width), int(height), float(resolution),
                   float(origin_x), float(origin_y), cells)

    def to_cell(self, x, y):
        """World (x, y) -> (row, col), or None when outside the map."""
        fx = (x - self.origin_x) / self.resolution
        fy = (y - self.origin_y) / self.resolution
        if not (math.isfinite(fx) and math.isfinite(fy)):
            return None
        col, row = math.floor(fx), math.floor(fy)
        if 0 <= row < self.height and 0 <= col < self.width:
            return row, col
        return None

    def to_world(self, row, col):
        """Centre of the cell (row, col) in world coordinates."""
        return (self.origin_x + (col + 0.5) * self.resolution,
                self.origin_y + (row + 0.5) * self.resolution)

    def downsample(self, factor):
        """Coarser grid: a block is occupied if any cell is, else unknown if
        any cell is, else free. Edge rows/columns that do not fill a block are
        padded with unknown cells, so a wall at the edge survives."""
        if factor < 1:
            raise ValueError("factor must be >= 1")
        h, w = -(-self.height // factor), -(-self.width // factor)
        c = np.full((h * factor, w * factor), UNKNOWN, dtype=np.int8)
        c[:self.height, :self.width] = self.cells
        blocks = c.reshape(h, factor, w, factor)
        occupied = (blocks >= OCCUPIED_AT).any(axis=(1, 3))
        unknown = (blocks == UNKNOWN).any(axis=(1, 3))
        out = np.zeros((h, w), dtype=np.int8)
        out[unknown] = UNKNOWN
        out[occupied] = 100
        return GridMap(w, h, self.resolution * factor,
                       self.origin_x, self.origin_y, out)


def blocked_mask(grid, radius_m, unknown_blocked=True):
    """Bool (H, W) mask, True = the robot centre cannot be there.

    A cell is blocked when its centre is within radius_m of an occupied cell's
    centre (exact disc, not rounded up to whole cells); unknown cells are
    blocked too when unknown_blocked (not dilated).
    """
    cells = grid.cells
    occupied = cells >= OCCUPIED_AT
    out = occupied.copy()
    if radius_m > 0:
        res = grid.resolution
        limit = (radius_m / res) ** 2 + 1e-9  # in squared cells
        r = int(math.floor(math.sqrt(limit)))
        h, w = occupied.shape
        pad = np.zeros((h + 2 * r, w + 2 * r), dtype=bool)
        pad[r:r + h, r:r + w] = occupied
        for dy in range(-r, r + 1):
            span = int(math.floor(math.sqrt(max(limit - dy * dy, 0.0))))
            for dx in range(-span, span + 1):
                out |= pad[r + dy:r + dy + h, r + dx:r + dx + w]
    if unknown_blocked:
        out |= cells == UNKNOWN
    return out
