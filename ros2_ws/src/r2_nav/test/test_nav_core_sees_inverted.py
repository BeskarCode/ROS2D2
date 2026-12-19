import math

from r2_nav.nav_core import sees

# The droid's lidar, 2026-12-19: hangs upside down under the skirt, Adjust measured these
DROID_LIDAR = {"type": "rplidar_c1", "x": 0.17, "y": 0.0, "z": 0.24, "yaw_deg": 93, "fov_deg": 360,
               "inverted": True, "blind_sectors": [[-167, -7]]}


def test_an_upside_down_lidar_sees_ahead():
    # its blind sector is in its own degrees: upside down the scan is mirrored, so is the sector
    assert sees({"lidar": DROID_LIDAR}, 0.0, True, {})


def test_an_upside_down_lidar_does_not_see_behind():
    assert not sees({"lidar": DROID_LIDAR}, math.pi, True, {})


def test_the_same_lidar_upright_would_be_blind_ahead():
    assert not sees({"lidar": dict(DROID_LIDAR, inverted=False)}, 0.0, True, {})
