import numpy as np
import pytest

from r2_nav.astar import (astar, carrot, line_free, nearest_free, path_length,
                          plan_path, simplify)
from r2_nav.grid_map import GridMap, blocked_mask


def open_grid(n=60):
    return np.zeros((n, n), dtype=bool)


def test_straight_line_in_open_space():
    p = astar(open_grid(), (5, 5), (5, 50))
    assert p[0] == (5, 5) and p[-1] == (5, 50) and len(p) == 46


def test_goes_round_a_wall():
    b = open_grid()
    b[0:50, 30] = True
    p = astar(b, (10, 10), (10, 50))
    assert p and all(not b[c] for c in p) and max(r for r, _ in p) >= 50


def test_no_path_through_a_closed_wall():
    b = open_grid()
    b[:, 30] = True
    assert astar(b, (10, 10), (10, 50)) is None


def test_no_corner_cutting():
    b = open_grid(4)
    b[0, 1] = b[1, 0] = True
    assert astar(b, (0, 0), (1, 1)) is None


def test_start_inside_the_inflation_snaps_out_but_a_buried_goal_is_none():
    g = GridMap.from_fields(60, 60, 0.05, 0.0, 0.0, [0] * 3600)
    b = open_grid()
    b[20:40, 20:40] = True
    assert plan_path(g, b, (1.05, 1.05), (2.5, 2.5)) is not None  # start 1 cell inside the block
    assert plan_path(g, b, (0.5, 0.5), (1.5, 1.5)) is None        # goal 0.5 m deep


def test_simplify_keeps_line_of_sight_only():
    assert simplify([(0, 0), (0, 1), (0, 2), (1, 3)], open_grid(5)) == [(0, 0), (1, 3)]


def test_carrot_lookahead_and_final():
    pts = [(0.0, 0.0), (2.0, 0.0)]
    t, rem, fin = carrot(pts, (0.0, 0.0))
    assert t == pytest.approx((0.8, 0.0)) and rem == pytest.approx(2.0) and not fin
    t, rem, fin = carrot(pts, (1.5, 0.0))
    assert t == (2.0, 0.0) and fin


def test_max_expansions_gives_none():
    assert astar(open_grid(200), (0, 0), (199, 199), max_expansions=10) is None


def test_blocked_start_or_goal_or_out_of_range_is_none():
    b = open_grid(10)
    b[5, 5] = True
    assert astar(b, (5, 5), (0, 0)) is None
    assert astar(b, (0, 0), (5, 5)) is None
    assert astar(b, (0, 0), (20, 20)) is None


def test_start_equals_goal():
    assert astar(open_grid(10), (3, 3), (3, 3)) == [(3, 3)]


def test_nearest_free_and_line_free():
    b = open_grid(10)
    b[4:7, 4:7] = True
    assert nearest_free(b, (0, 0), 3) == (0, 0)
    assert nearest_free(b, (5, 5), 1) is None
    assert nearest_free(b, (5, 5), 3) is not None
    assert not line_free(b, (0, 0), (9, 9))
    assert line_free(b, (0, 0), (0, 9))


def test_path_length_and_carrot_mid_path():
    pts = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0)]
    assert path_length(pts) == pytest.approx(2.0)
    t, rem, fin = carrot(pts, (0.9, 0.0), lookahead=0.5)
    assert t == pytest.approx((1.0, 0.4)) and rem == pytest.approx(1.1) and not fin


def test_line_free_does_not_slip_between_corner_touching_blocks():
    both = open_grid(4)
    both[0, 1] = both[1, 0] = True
    assert not line_free(both, (0, 0), (1, 1))
    one = open_grid(4)
    one[0, 1] = True
    assert not line_free(one, (0, 0), (1, 1))
    assert line_free(open_grid(4), (0, 0), (1, 1))


def test_carrot_float_drift_returns_last_point():
    rng = np.random.default_rng(7)
    for _ in range(200):
        pts = [tuple(p) for p in rng.uniform(0, 5, size=(8, 2))]
        pose = tuple(rng.uniform(0, 5, size=2))
        _, rem, _ = carrot(pts, pose, lookahead=1e9)
        t, rem2, fin = carrot(pts, pose, lookahead=np.nextafter(rem, 0.0))
        assert rem2 == pytest.approx(rem)
        assert fin or t != pts[-1]


def _walled_grid():
    """6 x 6 m at 0.05 m: wall at col 60 up to row 89, unknown block bottom-left."""
    cells = np.zeros((120, 120), dtype=np.int8)
    cells[0:90, 60] = 100
    cells[100:120, 0:30] = -1
    g = GridMap.from_fields(120, 120, 0.05, 0.0, 0.0, cells.ravel())
    return g, blocked_mask(g, 0.45)


def test_plan_path_goal_in_unknown_area_is_none():
    g, b = _walled_grid()
    assert plan_path(g, b, (0.525, 1.525), (0.525, 5.525)) is None


def test_plan_path_goal_pressed_against_a_wall_is_none():
    g, b = _walled_grid()
    # col 58 is 8 cells inside the wall's inflation, beyond the 5-cell goal snap
    assert plan_path(g, b, (0.525, 1.525), (2.925, 1.525)) is None


def test_plan_path_goes_round_the_wall_over_a_real_mask():
    g, b = _walled_grid()
    p = plan_path(g, b, (0.525, 1.525), (5.025, 1.525))
    assert p is not None
    assert all(not b[g.to_cell(x, y)] for x, y in p)
    assert max(y for _, y in p) >= 4.9  # went through the gap above the wall
