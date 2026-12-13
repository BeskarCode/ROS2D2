# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The rolling obstacle memory: what only a sonar or ToF saw, kept in odom for a few seconds."""
import math

import numpy as np
import pytest

from r2_nav.obstacle_memory import ObstacleMemory


def test_a_hit_is_remembered_in_odom_after_moving():
    m = ObstacleMemory()
    m.add(0.0, (0.0, 0.0, 0.0), np.array([[0.5, 0.0]]))
    p = m.points(1.0, (0.5, 0.2, math.pi / 2))
    assert len(p) == 1 and p[0] == pytest.approx([-0.2, 0.0], abs=0.05)


def test_hits_decay_after_decay_s():
    m = ObstacleMemory(decay_s=6.0)
    m.add(0.0, (0, 0, 0), np.array([[0.5, 0.0]]))
    assert len(m.points(5.9, (0, 0, 0))) == 1 and len(m.points(6.1, (0, 0, 0))) == 0


def test_the_grid_rolls_and_forgets_what_falls_off():
    m = ObstacleMemory()
    m.add(0.0, (0, 0, 0), np.array([[0.5, 0.0]]))
    for x in np.arange(0.0, 3.01, 0.25):
        m.points(0.1, (x, 0.0, 0.0))
    assert len(m.points(0.2, (3.0, 0.0, 0.0))) == 0


def test_the_grid_rolls_and_keeps_what_stays_on_it():
    m = ObstacleMemory()
    m.add(0.0, (0, 0, 0), np.array([[0.5, 0.0]]))
    for x in np.arange(0.0, 1.51, 0.25):
        m.points(0.1, (x, 0.0, 0.0))
    p = m.points(0.2, (1.5, 0.0, 0.0))
    assert len(p) == 1 and p[0] == pytest.approx([-1.0, 0.0], abs=0.05)


def test_nothing_added_gives_an_empty_array():
    assert ObstacleMemory().points(0.0, (0, 0, 0)).shape == (0, 2)


def test_clear_forgets_everything():
    m = ObstacleMemory()
    m.add(0.0, (0, 0, 0), np.array([[0.5, 0.0], [0.0, 0.6]]))
    m.clear()
    assert len(m.points(0.1, (0, 0, 0))) == 0


# the same sensor looking through a remembered cell and seeing further: it has gone
VIEW_AHEAD = (1, 0.0, 0.0, 0.0, math.radians(10), 1.2)        # (source bit, x, y, yaw, half cone, reading)


def test_the_sensor_that_saw_it_sees_past_it_now():
    m = ObstacleMemory()
    m.add(0.0, (0, 0, 0), np.array([[0.5, 0.0]]), source=1)
    m.free((0, 0, 0), [VIEW_AHEAD])
    assert len(m.points(0.1, (0, 0, 0))) == 0


def test_another_sensor_seeing_past_it_does_not_wipe_it():
    # the front ToF looks over a low box the floor ToF saw: the box stays
    m = ObstacleMemory()
    m.add(0.0, (0, 0, 0), np.array([[0.5, 0.0]]), source=2)
    m.free((0, 0, 0), [VIEW_AHEAD])
    assert len(m.points(0.1, (0, 0, 0))) == 1


def test_a_view_that_still_reaches_it_keeps_it():
    m = ObstacleMemory()
    m.add(0.0, (0, 0, 0), np.array([[0.5, 0.0]]), source=1)
    m.free((0, 0, 0), [(1, 0.0, 0.0, 0.0, math.radians(10), 0.5)])
    assert len(m.points(0.1, (0, 0, 0))) == 1


def test_a_view_elsewhere_keeps_it():
    m = ObstacleMemory()
    m.add(0.0, (0, 0, 0), np.array([[0.5, 0.0]]), source=1)
    m.free((0, 0, 0), [(1, 0.0, 0.0, math.pi / 2, math.radians(10), 1.2)])
    assert len(m.points(0.1, (0, 0, 0))) == 1


def test_two_sensors_on_one_cell_need_both_to_see_past_it():
    m = ObstacleMemory()
    m.add(0.0, (0, 0, 0), np.array([[0.5, 0.0]]), source=1)
    m.add(0.0, (0, 0, 0), np.array([[0.5, 0.0]]), source=2)
    m.free((0, 0, 0), [VIEW_AHEAD])
    assert len(m.points(0.1, (0, 0, 0))) == 1
    m.free((0, 0, 0), [(2, 0.0, 0.0, 0.0, math.radians(10), 1.2)])
    assert len(m.points(0.1, (0, 0, 0))) == 0


def test_a_coarse_cell_near_a_narrow_cone_is_freed_too():
    # Pi 4 cells are 10 cm: the centre of the cell a ToF hit falls in can be just outside its 25 deg cone
    m = ObstacleMemory(cell_m=0.10)
    m.add(0.0, (0, 0, 0), np.array([[0.43, 0.0]]), source=1)
    m.free((0, 0, 0), [(1, 0.23, 0.0, 0.0, math.radians(12.5), 1.2)])
    assert len(m.points(0.1, (0, 0, 0))) == 0
