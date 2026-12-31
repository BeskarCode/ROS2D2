# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The guided driving tests: what is measured in each, when one is not good enough, and the settings."""
import math

import numpy as np

from r2_nav.drive_calib import BY_ID, LIMITS, TESTS, Track, TrackBuilder, measure, settings


def track(seconds=6.0, drive=0.0, turn=0.0, v=0.0, w=0.0, a=1.0, b=5.0, late=0.3):
    """Power from a to b; R2 moves `late` s after it."""
    t = np.arange(0, seconds, 0.1)
    on, go = (t >= a) & (t < b), (t >= a + late) & (t < b + 0.1)
    return Track(t, on * drive, on * turn, go * v, go * w)


def test_every_test_can_be_measured():
    for t in TESTS:
        assert not measure(t, Track([], [], [], [], []))["ok"]
        assert measure(t, track())["ok"] == (t.kind == "still"), t.id


def test_still_refuses_a_stick_a_short_one_and_movement():
    s = BY_ID["still"]
    assert "stick" in measure(s, track(drive=10))["why"]
    assert "short" in measure(s, track(seconds=2))["why"]
    assert "moved" in measure(s, track(v=0.2, b=5))["why"]


def test_straight_gives_the_pace_and_the_power_per_speed():
    r = measure(BY_ID["straight"], track(drive=20, v=0.25))
    assert r["ok"] and abs(r["values"]["speed"] - 0.25) < 1e-6 and abs(r["values"]["units_per_mps"] - 80) < 1e-6
    r = measure(BY_ID["straight"], track(drive=20, v=0.25, b=2.0))
    assert not r["ok"] and "short" in r["why"] and r["values"]["speed"] > 0.2


def test_a_slow_start_gives_the_power_that_broke_it_away():
    r = measure(BY_ID["start"], track(drive=17, v=0.15))
    assert r["ok"] and r["values"]["drive_start"] == 17
    assert "too fast" in measure(BY_ID["start"], track(drive=30, v=0.6))["why"]


def test_a_spin_to_the_wrong_side_or_too_small_is_not_kept():
    left = BY_ID["spin_slow_left"]
    r = measure(left, track(turn=22, w=0.5))
    assert r["ok"] and r["values"]["turn_start"] == 22 and abs(r["values"]["creep"]) < 1e-9
    assert "to the right" in measure(left, track(turn=22, w=-0.5))["why"]
    assert "quarter" in measure(left, track(turn=22, w=0.5, b=2.5))["why"]
    assert "only turn" in measure(left, track(drive=20, turn=22, w=0.5))["why"]


def test_a_curve_gives_the_turn_power_per_rate():
    r = measure(BY_ID["curve_right"], track(drive=15, turn=-20, v=0.2, w=-0.4))
    assert r["ok"] and abs(r["values"]["turn_units_per_radps"] - 50) < 1e-6
    assert "to the left" in measure(BY_ID["curve_right"], track(drive=15, turn=20, v=0.2, w=0.4))["why"]


def test_settings_only_what_was_measured_and_always_within_limits():
    assert settings({}) == {}
    s = settings({"straight": measure(BY_ID["straight"], track(drive=20, v=0.25))})
    assert s["max_speed"] == 0.25 and s["drive_units_per_mps"] == 80 and "max_turn_deg" not in s
    wild = {t.id: {"values": {k: 1e6 for k in ("speed", "accel", "decel", "units_per_mps", "rate", "turn_accel", "creep",
                                               "turn_start", "drive_start", "turn_units_per_radps")}} for t in TESTS}
    out = settings(wild)
    assert set(out) == set(LIMITS)
    assert all(LIMITS[k][0] <= v <= LIMITS[k][1] for k, v in out.items())


def test_nothing_that_guards_people_is_ever_proposed():
    assert not {"safety_radius", "stop_distance", "half_width", "body", "max_units"} & set(LIMITS)


def test_the_track_from_what_the_mega_the_lidar_and_the_imu_say():
    b = TrackBuilder()
    for i in range(400):
        t = i / 100
        b.turn_rate(t, 0.3)
        if i % 10 == 0:
            b.pose(t, 0.2 * t, 0.0, 0.0)
        if i % 3 == 0 and t < 3:
            b.mega_line(t, "Motor: FootSpeed: -18")
            b.mega_line(t, "Turnnum: 7")
    b.mega_line(3.0, "FOOT STOPPED")
    tr = b.track()
    mid = (tr.t > 1) & (tr.t < 2.5)
    assert np.allclose(tr.v[mid], 0.2) and np.allclose(tr.w[mid], 0.3) and (tr.drive[mid] == -18).all() and (tr.turn[mid] == 7).all()
    assert (tr.drive[tr.t > 3.1] == 0).all()
    assert math.isclose(tr.t[1] - tr.t[0], 0.1)
