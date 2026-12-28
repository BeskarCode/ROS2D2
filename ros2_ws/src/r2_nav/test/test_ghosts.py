"""Lidar reflections that are not things (2026-12-28: 283 of 284 lidar stops were weak specks of 1-3 cm,
fixed to R2, under 0.6 m of the lidar). A black shoe is weak too, but wide: it must always be seen."""
import math
from types import SimpleNamespace

import numpy as np

from r2_nav.shaping import SensorInputs, ghost_rays

N = 720
INC = 2 * math.pi / N


def scan(things, wall=3.0, wall_q=15):
    """things: (first ray, rays, distance, intensity)."""
    r, q = np.full(N, wall, dtype=np.float32), np.full(N, wall_q, dtype=np.float32)
    for i, n, d, w in things:
        r[i:i + n], q[i:i + n] = d, w
    return SimpleNamespace(ranges=r, intensities=q, angle_min=-math.pi, angle_increment=INC, range_min=0.05, range_max=12.0)


def nearest(m):
    s = SensorInputs()
    s.on_scan_msg(1.0, m, (0.0, 0.0, 0.0))
    p = s.snapshot(1.0).scan_xy
    return float(np.hypot(p[:, 0], p[:, 1]).min())


def test_a_weak_speck_near_the_lidar_is_no_obstacle():
    assert nearest(scan([(400, 2, 0.41, 3)])) > 2.9
    assert nearest(scan([(400, 4, 0.41, 4), (100, 2, 0.35, 2)])) > 2.9


def test_a_black_shoe_or_leg_is_always_seen():
    for d in (0.2, 0.41, 0.6):
        rays = int(0.05 / d / INC)                    # 5 cm wide, as weak as a reflection
        assert nearest(scan([(400, rays, d, 2)])) < d + 0.01


def test_a_thin_thing_that_reflects_is_seen():
    assert nearest(scan([(400, 2, 0.41, 12)])) < 0.42      # a chair's metal leg


def test_a_weak_speck_joined_to_a_thing_is_part_of_it():
    assert nearest(scan([(400, 2, 0.41, 3), (402, 6, 0.42, 14)])) < 0.415


def test_farther_away_nothing_is_dropped():
    assert nearest(scan([(400, 2, 1.2, 3)])) < 1.21


def test_a_lidar_that_gives_no_intensity_is_not_filtered():
    m = scan([(400, 2, 0.41, 0)], wall_q=0)               # a simulator: all 0
    assert nearest(m) < 0.42
    m.intensities = []
    assert nearest(m) < 0.42


def test_the_thing_across_the_ends_of_the_scan_is_measured_whole():
    m = scan([(0, 4, 0.41, 3), (N - 4, 4, 0.41, 3)])      # 8 rays: 2.9 cm would be two specks of 4
    m.ranges[4:7] = m.ranges[N - 7:N - 4] = 0.41
    m.intensities[4:7] = m.intensities[N - 7:N - 4] = 3
    assert not ghost_rays(m.ranges, m.intensities, INC).any()
