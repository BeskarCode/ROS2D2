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
