# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""foot_calibrate drives a 40 kg droid: what lets it start and what stops it (2026-12-19 it hit a wall)."""
from r2_shadow_bridge.calib_guard import (MAX_DRIVE_UNITS, MAX_SECONDS, START_CLEAR_M, STOP_CLEAR_M,
                                          check_request, keep_going, may_start)


def test_only_forward_and_small():
    assert check_request(drive=40, turn=None, seconds=1.5) is None
    assert "forward" in check_request(drive=-20, turn=None, seconds=1.0)
    assert "turn" in check_request(drive=None, turn=15, seconds=1.0)
    assert check_request(drive=MAX_DRIVE_UNITS + 1, turn=None, seconds=1.0) is not None
    assert check_request(drive=40, turn=None, seconds=MAX_SECONDS + 0.1) is not None
    assert MAX_DRIVE_UNITS == 40 and MAX_SECONDS == 2.0


def test_no_start_without_a_fresh_lidar():
    assert "lidar" in may_start(clear_m=3.0, scan_age_s=None)
    assert "lidar" in may_start(clear_m=3.0, scan_age_s=1.0)


def test_no_start_with_something_in_the_way():
    why = may_start(clear_m=START_CLEAR_M - 0.01, scan_age_s=0.1)
    assert why is not None and "cm" in why
    assert may_start(clear_m=START_CLEAR_M, scan_age_s=0.1) is None
    assert START_CLEAR_M == 1.5


def test_stops_on_an_obstacle_a_stale_lidar_or_the_mode_off():
    assert keep_going(clear_m=2.0, scan_age_s=0.1, auto_on=True) is None
    assert "cm" in keep_going(clear_m=STOP_CLEAR_M - 0.01, scan_age_s=0.1, auto_on=True)
    assert "lidar" in keep_going(clear_m=2.0, scan_age_s=0.31, auto_on=True)
    assert "mode" in keep_going(clear_m=2.0, scan_age_s=0.1, auto_on=False)
    assert STOP_CLEAR_M == 1.0


from r2_shadow_bridge.calib_guard import AHEAD_DEG, sees_ahead


def test_the_corridor_must_be_where_the_lidar_looks():
    # this droid: upside down, its 0 deg 93 deg left, R2's leg hides 7..167 of its (mirrored) view
    droid = {"yaw_deg": 93, "fov_deg": 360, "inverted": True, "blind_sectors": [[-167, -7]]}
    assert sees_ahead(droid) is None
    assert AHEAD_DEG == 60
    # the same lidar not marked upside down: its blind sector would cover the front
    assert "blind" in sees_ahead({**droid, "inverted": False, "yaw_deg": -93 + 180})
    # a narrow field of view that does not reach 60 deg either side
    assert sees_ahead({"yaw_deg": 0, "fov_deg": 90, "blind_sectors": []}) is not None
    assert sees_ahead({"yaw_deg": 0, "fov_deg": 130, "blind_sectors": []}) is None
    # pointing backwards
    assert sees_ahead({"yaw_deg": 180, "fov_deg": 200, "blind_sectors": []}) is not None


from r2_shadow_bridge.calib_guard import travelled


def test_travelled_from_the_lidar_odometry():
    assert abs(travelled((0.0, 0.0), (0.6, 0.8)) - 1.0) < 1e-9
    assert travelled(None, (1.0, 0.0)) is None          # no /odom_rf2o: ask for the tape measure
    assert travelled((0.0, 0.0), None) is None
