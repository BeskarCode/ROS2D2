"""No automatic mode starts with the IMU not level (2026-12-28: it read 35 degrees, "levelled")."""
from r2_shadow_bridge.protocol import level_problem

OK = {"connected": True, "in_use": True, "levelled": True}


def test_level_and_fresh_may_start():
    assert level_problem(OK, 0.4, 1.2, 0.1) == ""


def test_levelled_long_ago_but_reading_35_degrees():
    assert "35 degrees" in level_problem(OK, 0.4, 34.9, 0.1)


def test_never_levelled():
    assert "not levelled" in level_problem({**OK, "levelled": False}, 0.4, 0.0, 0.1)


def test_no_imu_or_not_in_use_is_another_matter():
    assert level_problem(None, None, None, None) == ""
    assert level_problem({**OK, "connected": False, "levelled": False}, 0.4, None, None) == ""
    assert level_problem({**OK, "in_use": False}, 0.4, 34.9, 0.1) == ""
    assert level_problem(OK, 9.0, 34.9, 0.1) == ""


def test_an_old_tilt_is_not_believed():
    assert level_problem(OK, 0.4, 34.9, 5.0) == ""
