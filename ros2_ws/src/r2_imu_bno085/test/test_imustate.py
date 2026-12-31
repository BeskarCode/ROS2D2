# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Counters, /imu/status and the simulated IMU (pure, no ROS)."""

import json
import math

import pytest

from r2_imu_bno085.calib import DEFAULTS, Mount, linear_accel
from r2_imu_bno085.imustate import Stats, sim_sample, status


def test_fps_counts_the_last_second():
    s = Stats()
    for i in range(150):
        s.frame(i / 100, 0, 0, (0, 0, 9.80665))
    assert s.fps(1.49) == 100


def test_fps_is_zero_without_frames():
    assert Stats().fps(5.0) == 0


def test_bump_is_the_peak_without_gravity():
    s = Stats()
    s.frame(0.0, 0, 0, (0, 0, 9.80665))
    s.frame(0.5, 0, 0, (7.0, 0, 9.80665))
    assert s.bump(0.6) == pytest.approx(7.0) and s.bump(2.0) == 0.0


def test_last_second_keeps_raw_angles():
    s = Stats()
    for i in range(200):
        s.raw(i / 100, 179.0, 2.0)
    last = s.last_second(1.99)
    assert len(last) == 100 and last[0] == (179.0, 2.0)


def test_status_json():
    d = json.loads(status(connected=True, port="/dev/ttyAMA3", fps=100, bad_frames=0, cfg=DEFAULTS,
                          last_frame_age=0.01, bump=0.333, simulate=False, error=""))
    assert d["levelled"] is False and d["bump"] == 0.33 and d["box"] == "standing" and d["fps"] == 100
    assert set(d) == {"connected", "port", "fps", "bad_frames", "levelled", "level", "box", "front", "in_use",
                      "invert_yaw", "last_frame_age", "bump", "simulate", "error"}


def test_status_levelled_and_no_frame_yet():
    cfg = dict(DEFAULTS, level={"roll_deg": 179.0, "pitch_deg": 2.0})
    d = json.loads(status(connected=False, port="/dev/ttyAMA3", fps=0, bad_frames=3, cfg=cfg,
                          last_frame_age=None, bump=0.0, simulate=False, error=""))
    assert d["levelled"] is True and d["last_frame_age"] is None and d["level"]["roll_deg"] == 179.0


def test_sim_sample_is_still_on_average():
    s = sim_sample(0.0, 0)
    assert (s.roll, s.pitch, s.yaw) == pytest.approx((0, 0, 0))
    assert s.accel[2] == pytest.approx(9.80665, abs=0.4) and s.index == 0


def test_sim_sample_angles_and_gravity_agree():
    m = Mount(None, "+x")
    for i in range(200):
        t = i * 0.37
        s = sim_sample(t, i)
        _, p, r = m.to_r2(s.yaw, s.pitch, s.roll)
        push = (1.2 * math.sin(t * 1.3), 0.8 * math.sin(t * 0.9 + 1.0), 0.3 * math.sin(t * 2.1))
        assert linear_accel(p, r, m.vec(s.accel)) == pytest.approx(push, abs=1e-6)


def test_sim_sample_yaw_wraps():
    assert -180.0 <= sim_sample(20.0, 2000).yaw < 180.0 and sim_sample(20.0, 2000).index == 2000 % 256


from r2_imu_bno085.imustate import Impact


STILL_TILTED = (0.3, 6.6, 7.0)     # standing still, with gravity leaking 6.6 m/s² sideways (2026-12-19)


def _settle(imp, a, t0=0.0, s=2.0):
    """Feed `a` at 100 Hz for s seconds: what R2 felt before the knock."""
    t = t0
    while t < t0 + s:
        assert imp.step(t, a) is None
        t += 0.01
    return t


def test_standing_still_tilted_is_no_impact():
    # the chip's angles and its accelerometer disagree by ~20°: gravity leaks sideways, steadily
    _settle(Impact(threshold=6.0), STILL_TILTED)


def test_a_knock_sideways_or_ahead_is_an_impact():
    imp = Impact(threshold=6.0)
    t = _settle(imp, (0.5, 0.2, 9.8))                                        # driving: small
    assert imp.step(t, (-6.5, 1.2, 9.8)) == pytest.approx((7 ** 2 + 1) ** 0.5, abs=0.2)   # hit ahead


def test_a_knock_while_tilted_still_counts():
    imp = Impact(threshold=6.0)
    t = _settle(imp, STILL_TILTED)
    assert imp.step(t, (STILL_TILTED[0] + 7.0, STILL_TILTED[1], 7.0)) is not None


def test_up_and_down_is_not_an_impact():
    # a bump in the floor or the droid rocking on its feet: vertical, not something in the way
    imp = Impact(threshold=6.0)
    t = _settle(imp, (0.0, 0.0, 9.8))
    assert imp.step(t, (0.5, 0.5, 22.0)) is None


def test_one_impact_per_knock():
    imp = Impact(threshold=6.0, hold_s=1.0)
    t = _settle(imp, (0.0, 0.0, 9.8))
    assert imp.step(t, (8.0, 0.0, 9.8)) is not None
    assert imp.step(t + 0.05, (9.0, 0.0, 9.8)) is None          # the same knock ringing on
    t = _settle(imp, (0.0, 0.0, 9.8), t + 0.1, 1.5)
    assert imp.step(t, (8.0, 0.0, 9.8)) is not None


def test_a_slow_change_is_no_impact():
    # driving onto a ramp: the tilt (and the gravity leak) changes over a second, not at once
    imp = Impact(threshold=6.0)
    t = _settle(imp, (0.0, 0.0, 9.8))
    for i in range(100):
        assert imp.step(t + i * 0.01, (0.07 * i, 0.0, 9.8)) is None


def test_threshold_zero_switches_it_off():
    imp = Impact(threshold=0.0)
    imp.step(0.0, (0.0, 0.0, 9.8))
    assert imp.step(0.01, (50.0, 0.0, 9.8)) is None


def test_stats_frame_gives_the_linear_acceleration():
    lin = Stats().frame(0.0, 0.0, 0.0, (3.0, 0.0, 9.80665))
    assert lin[0] == pytest.approx(3.0) and lin[2] == pytest.approx(0.0, abs=1e-9)


def test_a_change_that_stays_is_one_impact_not_one_a_second():
    imp = Impact(threshold=6.0, hold_s=1.0)
    t = _settle(imp, (0.0, 0.0, 9.8))
    assert imp.step(t, (7.0, 0.0, 7.0)) is not None             # knocked onto a tilt, and stays there
    hits = sum(imp.step(t + 0.01 * i, (7.0, 0.0, 7.0)) is not None for i in range(1, 500))
    assert hits == 0
