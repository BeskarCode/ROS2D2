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


@pytest.mark.parametrize("turn_deg", [20, -20])
def test_a_tof_hit_is_kept_once_r2_turns_it_out_of_the_cone(turn_deg):
    # Pi 4 cells (10 cm): a ToF hits something on its axis, R2 turns ~20 deg, the ToF now reads far.
    # The thing is out of its 12.5 deg half cone, so the ToF says nothing about it: it stays.
    m = ObstacleMemory(cell_m=0.10)
    m.add(0.0, (0, 0, 0), np.array([[0.30, 0.0]]), source=1)
    turned = (0.0, 0.0, math.radians(turn_deg))
    m.free(turned, [(1, 0.0, 0.0, 0.0, math.radians(12.5), 1.2)])
    assert len(m.points(0.1, turned)) == 1


def test_raising_memory_s_does_not_bring_back_expired_cells():
    m = ObstacleMemory(decay_s=6.0)
    m.add(0.0, (0, 0, 0), np.array([[0.5, 0.0]]))
    assert len(m.points(7.0, (0, 0, 0))) == 0
    m.decay_s = 15.0               # the console raises memory_s
    assert len(m.points(8.0, (0, 0, 0))) == 0


def test_rolling_keeps_the_exact_hit_with_its_cell():
    # after the grid shifts, the exact hit still frees with its own sensor's view
    m = ObstacleMemory(cell_m=0.10)
    m.add(0.0, (0, 0, 0), np.array([[1.5, 0.0]]), source=1)
    pose = (1.2, 0.0, 0.0)
    m.points(0.1, pose)            # R2 drove 1.2 m: the grid has rolled
    assert len(m.points(0.1, pose)) == 1
    m.free(pose, [(1, 0.0, 0.0, 0.0, math.radians(12.5), 1.2)])
    assert len(m.points(0.2, pose)) == 0


# ---------- a step down is remembered too ----------
import os  # noqa: E402

from r2_nav.nav_core import Navigator, parse_nav  # noqa: E402
from r2_sensors.config import load_sensors  # noqa: E402

SENSORS = load_sensors(os.path.join(os.path.dirname(__file__), "..", "..", "r2_sensors", "test", "sensors_tests.yaml"))

def test_a_step_down_is_remembered_after_turning_away():
    # 2026-12-24, simulated: it stopped at the edge, turned to look for a way out, forgot the edge and
    # went back to it from the side, closer each time, until a foot was over it
    nav = Navigator(parse_nav(""), SENSORS)
    nav.start_forward(0.0)
    s = SENSORS["tof_floor"]
    flat = s["z"] / math.sin(math.radians(s["pitch_deg"]))
    edge = s["x"] + s["z"] / math.tan(math.radians(s["pitch_deg"]))      # where its beam should meet the floor
    clear = {n: None for n in SENSORS if n != "lidar"}
    nav.step(0.0, (0.0, 0.0, 0.0), [], {**clear, "tof_floor": None}, True)
    assert not len(nav.drops.points(0.0, (0.0, 0.0, 0.0)))                # no reading yet: not a drop
    nav.step(0.1, (0.0, 0.0, 0.0), [], {**clear, "tof_floor": flat}, True)
    nav.step(0.2, (0.0, 0.0, 0.0), [], {**clear, "tof_floor": None}, True)
    kept = nav.drops.points(0.3, (0.0, 0.0, math.pi / 2))                 # turned left: the edge is on its right
    assert len(kept) and min(math.hypot(x, y + edge) for x, y in kept) < 0.08
    assert len(nav.drops.points(25.0, (0.0, 0.0, 0.0))) and not len(nav.drops.points(31.0, (0.0, 0.0, 0.0)))
    nav.step(25.0, (0.0, 0.0, 0.0), [], {**clear, "tof_floor": None}, True)
    nav.on_mode_change()                                                 # a fresh start
    assert not len(nav.drops.points(25.1, (0.0, 0.0, 0.0)))
