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


def looks(scans, pose=(0.0, 0.0, 0.0)):
    """The nearest thing seen after each scan (one every 0.1 s)."""
    s, out = SensorInputs(), []
    for i, m in enumerate(scans):
        s.on_scan_msg(i * 0.1, m, pose)
        p = s.snapshot(i * 0.1).scan_xy
        out.append(float(np.hypot(p[:, 0], p[:, 1]).min()))
    return out


RAYS_4CM = int(0.04 / 0.44 / INC) + 1


def test_reflections_side_by_side_that_flicker_are_no_obstacle():
    # 2026-12-28 13:49: 7-14 weak rays, 3-7.5 cm, one scan yes and the next ones no: it stopped every second
    ghost, clear = scan([(400, RAYS_4CM, 0.44, 4)]), scan([])
    assert min(looks([clear, clear, ghost, clear, ghost, ghost, clear, clear, ghost])) > 2.9


def test_a_thin_dark_thing_that_stays_counts_after_two_tenths_of_a_second():
    clear = scan([])
    d = looks([clear, clear, clear] + [scan([(400 + i, RAYS_4CM, 0.44 - 0.02 * i, 3)]) for i in range(5)])
    assert min(d[:5]) > 2.9 and max(d[5:]) < 0.45         # it comes nearer as R2 drives: still the same thing


def test_a_dark_leg_counts_at_once():
    clear, rays = scan([]), int(0.09 / 0.44 / INC) + 1
    assert looks([clear, clear, clear, scan([(400, rays, 0.44, 2)])])[-1] < 0.45


def test_with_nothing_to_compare_with_a_doubtful_thing_counts():
    m = scan([(400, RAYS_4CM, 0.44, 3)])
    assert looks([m])[0] < 0.45
    s = SensorInputs()
    for t in (0.0, 0.1, 0.2, 1.5):                        # the lidar went silent for a while
        s.on_scan_msg(t, scan([]) if t < 1 else m, (0.0, 0.0, 0.0))
        p = s.snapshot(t).scan_xy
    assert np.hypot(p[:, 0], p[:, 1]).min() < 0.45
# The place (2026-12-28, strict truth on the day's bags: 43 of 4841 real things dropped without it, 29 with
# it): a thin dark leg stays where it is in the room while R2 drives; a reflection travels with R2.

def room(things, x, specks=()):
    """What the lidar at (x, 0), looking along +x, sees of things at (X, Y, intensity), 2 rays each; specks:
    (first ray, distance, intensity), fixed to R2."""
    rays = [(int(round((math.atan2(Y, X - x) + math.pi) / INC)), 2, math.hypot(X - x, Y), q) for X, Y, q in things]
    return scan(rays + [(i, 2, d, q) for i, d, q in specks])


def drive(scan_at, xs, dt=0.1, odom=True):
    """The nearest thing seen after each scan, one every dt with the lidar at each x."""
    s, out = SensorInputs(), []
    for i, x in enumerate(xs):
        s.on_scan_msg(i * dt, scan_at(x), (0.0, 0.0, 0.0))
        p = s.snapshot(i * dt, odom=(x, 0.0, 0.0) if odom else None).scan_xy
        out.append(float(np.hypot(p[:, 0], p[:, 1]).min()))
    return out


ALONG = [0.025 * i for i in range(17)]                    # 0.25 m/s, 0.4 m


def leg(x):
    return room([(0.9, 0.1, 3)], x)                       # a black chair leg, 2 rays: 0.5-1.2 cm


def test_a_thin_dark_leg_that_stays_in_the_room_counts_once_r2_has_moved():
    d = drive(leg, ALONG)
    assert max(d[-4:]) < 0.65                             # seen before R2 gets to it


def test_a_speck_that_travels_with_r2_is_still_a_reflection():
    assert min(drive(lambda x: room([], x, [(400, 0.41, 3)]), ALONG)) > 2.5


def test_a_speck_where_r2_saw_through_before_is_a_reflection():
    # it flickers at places R2 had already looked past
    seen = [i for i, d in enumerate(drive(lambda x: room([(x + 0.45, 0.1, 3)] if round(x / 0.025) % 4 == 3 else [], x), ALONG)) if d < 2.5]
    assert not seen


def test_without_odometry_or_standing_still_the_filter_is_the_one_before():
    assert min(drive(lambda x: leg(0.35), ALONG, odom=False)) > 2.5
    s = SensorInputs()
    for i in range(20):
        s.on_scan_msg(i * 0.1, leg(0.35), (0.0, 0.0, 0.0))
        p = s.snapshot(i * 0.1, odom=(0.35, 0.0, 0.0)).scan_xy
        assert np.hypot(p[:, 0], p[:, 1]).min() > 2.5


def test_the_place_never_drops_anything_the_filter_before_kept():
    # whatever the looks say, a thing that is not weak, near and narrow counts
    for thing in ((0.9, 0.1, 12), (1.3, 0.1, 3)):
        a, b = drive(lambda x: room([thing], x), ALONG), drive(lambda x: room([thing], x), ALONG, odom=False)
        assert all(p <= q for p, q in zip(a, b))
