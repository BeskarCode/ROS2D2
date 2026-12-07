# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The written-out to_r2 and linear_accel give what the matrix versions gave."""
import random

import pytest

from r2_imu_bno085.calib import FRONT_ARROW, Mount, linear_accel, linear_accel_slow


@pytest.mark.parametrize("level", [None, {"roll_deg": -175.72, "pitch_deg": 0.23}, {"roll_deg": 8.0, "pitch_deg": -11.5}])
@pytest.mark.parametrize("front", list(FRONT_ARROW))
def test_to_r2_same_as_the_matrices(level, front):
    m = Mount(level, front)
    rnd = random.Random(7)
    for _ in range(2000):
        y, p, r = rnd.uniform(-180, 180), rnd.uniform(-89, 89), rnd.uniform(-180, 180)
        fast, slow = m.to_r2(y, p, r), m.to_r2_slow(y, p, r)
        for a, b in zip(fast, slow):
            assert abs((a - b + 180) % 360 - 180) < 1e-6


def test_linear_accel_same_as_the_matrices():
    rnd = random.Random(3)
    for _ in range(2000):
        p, r = rnd.uniform(-89, 89), rnd.uniform(-180, 180)
        a = (rnd.uniform(-20, 20), rnd.uniform(-20, 20), rnd.uniform(-20, 20))
        assert linear_accel(p, r, a) == pytest.approx(linear_accel_slow(p, r, a), abs=1e-9)


def test_publish_every():
    from r2_imu_bno085.imustate import publish_every
    assert publish_every(100.0, 50.0) == 2
    assert publish_every(100.0, 100.0) == 1
    assert publish_every(100.0, 200.0) == 1        # faster than the chip: every frame
    assert publish_every(100.0, 20.0) == 5
    assert publish_every(100.0, 0.0) == 1          # nonsense: every frame
