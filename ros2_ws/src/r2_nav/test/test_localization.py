import math

import numpy as np
import pytest

from r2_nav.grid_map import GridMap
from r2_nav.localization import LocalizationWatch, match_ratio

WALL = GridMap.from_fields(100, 100, 0.05, -2.5, -2.5, [100 if c == 80 else 0 for r in range(100) for c in range(100)])
ON_WALL = np.array([[1.5, y] for y in np.linspace(-1.0, 1.0, 50)])


def test_match_ratio_on_the_wall_and_off_it():
    assert match_ratio(WALL, (0.0, 0.0, 0.0), ON_WALL) == pytest.approx(1.0)
    assert match_ratio(WALL, (0.5, 0.0, 0.0), ON_WALL) < 0.2
    assert match_ratio(WALL, (0.0, 0.0, 0.0), ON_WALL[:10]) is None


def test_match_ratio_ignores_far_and_non_finite_points():
    far = np.vstack([ON_WALL[:20], np.full((40, 2), 20.0), [[np.nan, 0.0]]])
    assert match_ratio(WALL, (0.0, 0.0, 0.0), far) is None


def test_unknown_until_the_first_transform():
    assert LocalizationWatch().state(0.0) == "unknown"


def test_good_matches_make_it_ok_and_a_stale_tf_loses_it():
    w = LocalizationWatch()
    for t in range(0, 25):
        w.on_map_odom(t / 10, 0, 0, 0)
        w.on_match(t / 10, 0.9)
    assert w.state(2.5) == "ok" and w.state(3.6) == "lost"


def test_a_jump_is_lost_until_matches_recover():
    w = LocalizationWatch()
    for t in range(25):
        w.on_map_odom(t / 10, 0, 0, 0)
        w.on_match(t / 10, 0.9)
    w.on_map_odom(2.5, 0.5, 0, 0)
    assert w.state(2.5) == "lost"
    for t in range(26, 50):
        w.on_map_odom(t / 10, 0.5, 0, 0)
        w.on_match(t / 10, 0.9)
    assert w.state(4.9) == "ok"


def test_no_map_is_never_ok():
    w = LocalizationWatch()
    for t in range(100):
        w.on_match(t / 10, None)
    assert w.state(9.9) != "ok"


def test_matches_without_any_transform_are_never_ok():
    w = LocalizationWatch()
    for t in range(100):
        w.on_match(t / 10, 0.95)
    assert w.state(9.9) == "unknown"


def test_started_in_the_wrong_place_is_lost():
    w = LocalizationWatch()
    for t in range(40):
        w.on_map_odom(t / 10, 0, 0, 0)
        w.on_match(t / 10, 0.2)
    assert w.state(3.9) == "lost"
    assert w.why


def test_a_rotation_jump_is_lost():
    w = LocalizationWatch()
    for t in range(25):
        w.on_map_odom(t / 10, 0, 0, 0)
        w.on_match(t / 10, 0.9)
    w.on_map_odom(2.5, 0, 0, 0.5)
    assert w.state(2.5) == "lost"


def _ok_watch(n=25):
    w = LocalizationWatch()
    for t in range(n):
        w.on_map_odom(t / 10, 0, 0, 0)
        w.on_match(t / 10, 0.9)
    return w


def test_recovery_after_lost_needs_good_s_of_good_matches():
    w = _ok_watch()
    w.on_map_odom(2.5, 0.5, 0, 0)
    assert w.state(2.5) == "lost"
    for t in range(26, 45):
        w.on_map_odom(t / 10, 0.5, 0, 0)
        w.on_match(t / 10, 0.9)
    assert w.state(4.4) == "lost"          # only 1.9 s of good matches
    w.on_map_odom(4.7, 0.5, 0, 0)
    w.on_match(4.7, 0.9)
    assert w.state(4.7) == "ok"
    assert w.why == ""


def test_jump_right_after_recovery_is_lost_again():
    w = _ok_watch()
    w.on_map_odom(2.5, 0.5, 0, 0)
    for t in range(26, 50):
        w.on_map_odom(t / 10, 0.5, 0, 0)
        w.on_match(t / 10, 0.9)
    assert w.state(4.9) == "ok"
    w.on_map_odom(5.0, 1.5, 0, 0)
    assert w.state(5.0) == "lost"


def test_non_finite_transform_is_not_ok():
    w = _ok_watch()
    w.on_map_odom(2.5, float("nan"), 0, 0)
    assert w.state(2.5) == "lost"
    for t in range(26, 50):
        w.on_map_odom(t / 10, float("inf"), 0, 0)
        w.on_match(t / 10, 0.9)
    assert w.state(4.9) != "ok"


def test_none_alone_never_makes_ok():
    w = LocalizationWatch()
    for t in range(100):
        w.on_map_odom(t / 10, 0, 0, 0)
        w.on_match(t / 10, None)
    assert w.state(9.9) == "unknown"
    assert w.why == "no scan match"


def test_ok_expires_to_unknown_when_matches_stop():
    w = LocalizationWatch()
    for t in range(90):
        w.on_map_odom(t / 10, 0, 0, 0)
        if t < 30:
            w.on_match(t / 10, 0.9)
    assert w.state(2.9) == "ok"
    assert w.state(8.9) == "unknown"
    assert w.why == "no scan match"


def test_one_bad_match_does_not_drop_ok_but_a_streak_loses_it():
    w = _ok_watch()
    w.on_map_odom(2.5, 0, 0, 0)
    w.on_match(2.5, 0.1)
    assert w.state(2.5) == "ok"
    for t in range(26, 60):
        w.on_map_odom(t / 10, 0, 0, 0)
        w.on_match(t / 10, 0.1)
    assert w.state(5.9) == "lost"


def test_middling_match_keeps_state_and_resets_the_bad_streak():
    w = _ok_watch()
    for t in range(25, 60):          # 3.5 s of bad matches, cut by one 0.55 at 4.0
        w.on_map_odom(t / 10, 0, 0, 0)
        w.on_match(t / 10, 0.55 if t == 40 else 0.1)
    assert w.state(5.9) == "ok"


def test_a_match_gap_voids_a_pending_good_streak():
    w = LocalizationWatch()
    for t in range(80):
        w.on_map_odom(t / 10, 0, 0, 0)
    w.on_match(0.0, 0.9)
    w.on_map_odom(8.0, 0, 0, 0)
    w.on_match(8.0, 0.9)
    assert w.state(8.0) == "unknown"


def test_a_match_gap_voids_ok_even_if_on_match_comes_before_state():
    w = _ok_watch()
    for t in range(25, 80):
        w.on_map_odom(t / 10, 0, 0, 0)
    w.on_map_odom(8.0, 0, 0, 0)
    w.on_match(8.0, 0.9)
    assert w.state(8.0) != "ok"
    for t in range(81, 106):
        w.on_map_odom(t / 10, 0, 0, 0)
        w.on_match(t / 10, 0.9)
    assert w.state(10.5) == "ok"


def _settled(w):
    for t in range(0, 20):
        w.on_map_odom(t / 10, 0, 0, 0, odom_pose=(8.0, 0.0, 0.0))


def test_small_heading_correction_far_from_the_odom_origin_is_not_a_jump():
    w = LocalizationWatch()
    _settled(w)
    # 0.04 rad about the origin moves the map->odom translation by 0.32 m at
    # d = 8 m, but R2 itself stays put in the map frame: here the correction
    # is the one that keeps R2's map pose still (rotation about R2).
    th = 0.04
    # new transform maps odom (8, 0) to the same map point as the old one
    x = 8.0 - 8.0 * math.cos(th)
    y = -8.0 * math.sin(th)
    w.on_map_odom(2.0, x, y, th, odom_pose=(8.0, 0.0, 0.0))
    assert w._lost is False and w.why == ""


def test_real_shift_of_the_map_pose_is_a_jump():
    w = LocalizationWatch()
    _settled(w)
    w.on_map_odom(2.0, 0.40, 0.0, 0.0, odom_pose=(8.0, 0.0, 0.0))
    assert w._lost and w.why == "map->odom jumped"


def test_without_odom_pose_the_jump_is_measured_at_the_origin():
    w = LocalizationWatch()
    w.on_map_odom(0.0, 0, 0, 0)
    w.on_map_odom(0.1, 0, 0, 0.04)
    assert not w._lost
    w.on_map_odom(0.2, 0.5, 0, 0.04)
    assert w._lost
