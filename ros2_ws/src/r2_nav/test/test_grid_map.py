import numpy as np
import pytest

from r2_nav.astar import plan_path
from r2_nav.grid_map import GridMap, blocked_mask


def grid(rows):
    """'#' occupied, '.' free, '?' unknown; row 0 = y origin."""
    data = [{"#": 100, ".": 0, "?": -1}[c] for r in rows for c in r]
    return GridMap.from_fields(len(rows[0]), len(rows), 0.05, -1.0, -1.0, data)


def test_to_cell_and_back_round_trip():
    g = grid(["." * 40] * 40)
    r, c = g.to_cell(0.12, -0.33)
    assert g.to_world(r, c) == pytest.approx((0.125, -0.325))


def test_outside_the_map_is_none():
    assert grid(["." * 4] * 4).to_cell(5.0, 0.0) is None


def test_inflate_blocks_within_the_radius_only():
    rows = ["." * 41] * 41
    rows = rows[:20] + ["." * 20 + "#" + "." * 20] + rows[21:]
    m = blocked_mask(grid(rows), 0.36)
    assert m[20, 27] and not m[20, 29]


def test_unknown_is_blocked_unless_asked():
    g = grid(["..?.."])
    assert blocked_mask(g, 0.0)[0, 2]
    assert not blocked_mask(g, 0.0, unknown_blocked=False)[0, 2]


def test_downsample_keeps_an_occupied_cell():
    assert grid(["#.", ".."]).downsample(2).cells[0, 0] == 100


def test_downsample_unknown_beats_free():
    assert grid(["?.", ".."]).downsample(2).cells[0, 0] == -1
    assert grid(["..", ".."]).downsample(2).cells[0, 0] == 0


def test_downsample_geometry():
    d = grid(["." * 6] * 4).downsample(2)
    assert (d.width, d.height, d.resolution) == (3, 2, pytest.approx(0.1))
    assert (d.origin_x, d.origin_y) == (-1.0, -1.0)


def test_downsample_keeps_a_wall_on_the_partial_edge_block():
    rows = ["." * 5] * 4 + ["....#"]
    d = grid(rows).downsample(2)
    assert (d.width, d.height) == (3, 3)
    assert d.cells[2, 2] == 100


def test_to_cell_non_finite_is_none():
    g = grid(["." * 4] * 4)
    assert g.to_cell(float("nan"), 0.0) is None
    assert g.to_cell(0.0, float("inf")) is None


def _door_grid(res, door_w, offset, size_m=6.0):
    """Wall column at x = 3 m with a door of door_w metres starting at
    y = 2.5 m + offset (cells whose centre is outside the gap are walls)."""
    n = int(round(size_m / res))
    cells = np.zeros((n, n), dtype=np.int8)
    wall_col = int(3.0 / res)
    ys = (np.arange(n) + 0.5) * res
    lo = 2.5 + offset
    cells[(ys < lo) | (ys > lo + door_w), wall_col] = 100
    return GridMap.from_fields(n, n, res, 0.0, 0.0, cells.ravel())


def _passes(res, door_w, offset, radius=0.45):
    g = _door_grid(res, door_w, offset)
    b = blocked_mask(g, radius)
    return plan_path(g, b, (1.0, 3.0), (5.0, 3.0)) is not None


@pytest.mark.parametrize("res", [0.10, 0.05])
def test_one_metre_door_passes_at_every_sub_cell_offset(res):
    offsets = [k * res / 7 for k in range(7)]
    assert all(_passes(res, 1.0, o) for o in offsets)


@pytest.mark.parametrize("res", [0.10, 0.05])
def test_door_narrower_than_the_robot_stays_blocked(res):
    offsets = [k * res / 7 for k in range(7)]
    assert not any(_passes(res, 0.8, o) for o in offsets)


def test_inflation_is_an_exact_disc_not_rounded_up():
    g = GridMap.from_fields(21, 1, 0.10, 0.0, 0.0,
                            [100 if c == 10 else 0 for c in range(21)])
    m = blocked_mask(g, 0.45)[0]
    assert m[6] and not m[5] and m[14] and not m[15]
