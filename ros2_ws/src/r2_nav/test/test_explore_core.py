# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Explore: which edge of the map to go to next, and the states of the mode."""
import math

import numpy as np

from r2_nav.explore_core import LowThings, edges, with_robot
from r2_nav.grid_map import GridMap

RES = 0.05
PLAN = 0.45


def grid(cells, x0, y0):
    return GridMap(cells.shape[1], cells.shape[0], RES, x0, y0, cells.astype(np.int8))


def box(w_m, h_m, fill=0):
    """A room of w x h with its walls, its bottom left corner at (0, 0)."""
    c = np.full((round(h_m / RES), round(w_m / RES)), fill)
    c[0, :] = c[-1, :] = c[:, 0] = c[:, -1] = 100
    return c


def corridor():
    """1.4 m wide, R2 at (0, 0): the lidar does not see behind, the map starts 6 cm ahead of him."""
    c = np.zeros((28, 100))
    c[0, :] = c[-1, :] = 100
    c[:, 50:] = -1                                   # known 2.5 m ahead
    return grid(c, 0.06, -0.7)


def test_robot_outside_his_own_map_still_gets_goals():
    g = corridor()
    assert g.to_cell(0.0, 0.0) is None
    pose = (0.0, 0.0, 0.0)
    got = edges(with_robot(g, pose), pose, PLAN)
    assert got and got[0].goal[0] > 0.7


def test_with_robot_never_frees_a_wall_and_keeps_the_map():
    g = corridor()
    big = with_robot(g, (0.0, 0.0, 0.0), foot_m=0.8)
    r, c = big.to_cell(0.3, 0.675)
    assert big.cells[r, c] == 100
    for x, y in ((1.0, 0.0), (2.0, 0.3), (4.0, 0.0)):
        assert big.cells[big.to_cell(x, y)] == g.cells[g.to_cell(x, y)]
    assert big.to_cell(-0.6, 0.0) is not None


def test_with_robot_leaves_a_map_that_holds_him_as_it_is():
    g = grid(box(6, 4), 0.0, 0.0)
    out = with_robot(g, (3.0, 2.0, 0.0))
    assert out.cells.shape == g.cells.shape and (out.cells == g.cells).all()


def test_closed_known_room_has_no_edges():
    assert edges(grid(box(6, 4), 0.0, 0.0), (3.0, 2.0, 0.0), PLAN) == []


def two_rooms(door):
    c = box(6, 4)
    c[:, 60] = 100                                   # a wall across at x = 3
    c[1:-1, 90:-1] = -1                              # the second room, half seen
    if door:
        c[28:52, 60] = 0
    return grid(c, 0.0, 0.0)


def test_an_edge_behind_a_wall_is_not_reached_through_it():
    pose = (1.5, 2.0, 0.0)
    assert edges(two_rooms(door=False), pose, PLAN) == []
    got = edges(two_rooms(door=True), pose, PLAN)
    assert got and all(e.goal[0] > 3.0 for e in got)


def test_the_goal_is_clear_of_walls_and_not_at_his_feet():
    g, pose = two_rooms(door=True), (4.2, 2.0, 0.0)
    for e in edges(g, pose, PLAN):
        assert math.hypot(e.goal[0] - pose[0], e.goal[1] - pose[1]) >= 0.5
        assert 0.4 < e.goal[1] < 3.6 and 3.4 < e.goal[0] < 5.6


def test_bad_centres_and_far_ones_are_left_out():
    g, pose = two_rooms(door=True), (1.5, 2.0, 0.0)
    got = edges(g, pose, PLAN)
    left = edges(g, pose, PLAN, bad=[got[0].centre])
    assert len(left) < len(got) and got[0].centre not in [e.centre for e in left]
    assert edges(g, pose, PLAN, start=pose[:2], radius=2.0) == []


def test_nowhere_free_near_him_is_no_edges():
    c = box(6, 4, fill=100)
    c[:, 80:] = -1
    assert edges(grid(c, 0.0, 0.0), (1.0, 2.0, 0.0), PLAN) == []


def test_low_things_block_and_clear():
    g, low = two_rooms(door=True), LowThings()
    assert low.overlay(g) is g
    low.add([(1.0, 1.0), (50.0, 50.0), (float("nan"), 0.0)])     # one outside the map, one that is no point
    out = low.overlay(g)
    assert out.cells[out.to_cell(1.0, 1.0)] == 100 and g.cells[g.to_cell(1.0, 1.0)] == 0
    assert (out.cells != g.cells).sum() <= 9
    low.clear()
    assert low.overlay(g) is g


def test_a_low_thing_in_the_door_closes_it():
    g, low = two_rooms(door=True), LowThings()
    low.add([(3.0, 2.0)])
    assert edges(low.overlay(g), (1.5, 2.0, 0.0), PLAN) == []
