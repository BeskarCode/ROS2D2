import numpy as np
import pytest

from r2_nav.astar import (astar, carrot, line_free, nearest_free, path_length,
                          plan_path, simplify)
from r2_nav.grid_map import GridMap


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
