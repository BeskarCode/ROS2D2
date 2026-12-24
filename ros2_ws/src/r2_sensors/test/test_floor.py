# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The floor rule every mode, the simulator and the console share (floor_cases.json is also run by
the console's sensormath.test.mjs, so both give the same numbers)."""
import json
import math
import os

import pytest

from r2_sensors.floor import calibrated, computed_floor, floor_limits, floor_normal, floor_problem, is_floor

S40 = {"z": 0.26, "pitch_deg": 40.0, "mode": "floor", "step_cm": 3.0, "obstacle_cm": 3.0}
CASES = json.load(open(os.path.join(os.path.dirname(__file__), "floor_cases.json"), encoding="utf-8"))


@pytest.mark.parametrize("case", CASES)
def test_shared_cases(case):
    lo, hi = floor_limits(case["sensor"])
    assert lo == pytest.approx(case["low"], abs=1e-6) and hi == pytest.approx(case["high"], abs=1e-6)
    assert floor_problem(case["sensor"], case["reading"]) == case["problem"]


def test_3_cm_at_40_degrees_is_about_4_7_cm_of_reading():
    lo, hi = floor_limits(S40)
    assert computed_floor(S40) == pytest.approx(0.4045, abs=1e-3)
    assert hi - computed_floor(S40) == pytest.approx(0.03 / math.sin(math.radians(40)), abs=1e-9)
    assert computed_floor(S40) - lo == pytest.approx(0.0467, abs=1e-3)


def test_a_calibration_moves_the_band():
    s = {**S40, "floor_normal": 0.45, "floor_at": {"z": 0.26, "pitch_deg": 40.0}}
    lo, hi = floor_limits(s)
    assert calibrated(s) and lo < 0.45 < hi and lo == pytest.approx(0.45 - 0.0467, abs=1e-3)


def test_a_calibration_at_another_angle_or_height_is_not_used():
    for at in ({"z": 0.26, "pitch_deg": 35.0}, {"z": 0.30, "pitch_deg": 40.0}):
        s = {**S40, "floor_normal": 0.45, "floor_at": at}
        assert not calibrated(s) and floor_normal(s) == computed_floor(s)
    assert not calibrated({**S40, "floor_normal": 0.45})          # no floor_at: where was it calibrated?


def test_floor_problem_at_the_limits_and_no_echo():
    lo, hi = floor_limits(S40)
    assert floor_problem(S40, lo - 0.001) == "something low" and floor_problem(S40, lo + 0.001) is None
    assert floor_problem(S40, hi + 0.001) == "no floor" and floor_problem(S40, None) == "no floor"


def test_mode_overrides_the_angle_and_the_angle_decides_without_it():
    assert is_floor({**S40, "pitch_deg": 20, "mode": "floor"}) and not is_floor({**S40, "mode": "free"})
    assert is_floor({"z": 0.26, "pitch_deg": 40}) and not is_floor({"z": 0.26, "pitch_deg": 30})


def test_a_sensor_without_margins_uses_3_cm():
    assert floor_limits({"z": 0.26, "pitch_deg": 40}) == pytest.approx(floor_limits(S40))
