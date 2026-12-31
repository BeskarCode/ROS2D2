# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""R2 finds himself on a map: drawn rooms and a drawn lidar (100 degrees to each side, 47 cm ahead of the centre)."""
import math

import numpy as np
import pytest

from r2_nav.locate_core import MAX_PERCENT, MIN_PERCENT, Locator, join_scans, percent_of, wall_distance

LIDAR = (0.47, 0.0)
RES = 0.05


def box(x0, y0, x1, y1):
    return [(x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)]


HOUSE = (box(-4, -3, 4, 3) + [(0.5, -3, 0.5, 0.2), (0.5, 1.2, 0.5, 3), (-4, 0.8, -2, 0.8)]
         + box(-3.6, -2.7, -2.0, -2.0) + box(2.8, 1.6, 3.6, 2.7) + box(1.4, -2.8, 2.0, -2.2))
OTHER = box(-2.6, -4.4, 2.6, 4.4) + [(-2.6, -1.5, 0.6, -1.5), (0.9, 1.4, 2.6, 1.4)] + box(-2.2, 2.6, -0.9, 3.5)
EMPTY = box(-3, -2, 3, 2)
CORRIDOR = box(-12, -0.9, 12, 0.9)


def drawn(walls):
    s = np.array(walls, float)
    ox, oy = min(s[:, 0].min(), s[:, 2].min()) - 0.3, min(s[:, 1].min(), s[:, 3].min()) - 0.3
    w = int((max(s[:, 0].max(), s[:, 2].max()) + 0.3 - ox) / RES) + 1
    h = int((max(s[:, 1].max(), s[:, 3].max()) + 0.3 - oy) / RES) + 1
    cells = np.zeros((h, w), np.int8)
    for x0, y0, x1, y1 in walls:
        t = np.linspace(0, 1, int(math.hypot(x1 - x0, y1 - y0) / 0.02) + 2)
        cells[((y0 + t * (y1 - y0) - oy) / RES).astype(int), ((x0 + t * (x1 - x0) - ox) / RES).astype(int)] = 100
    return Locator(cells, RES, ox, oy)


def scan(walls, pose, noise=0.01, seed=1):
    x, y, th = pose
    lx, ly = x + LIDAR[0] * math.cos(th), y + LIDAR[0] * math.sin(th)
    a = np.radians(np.arange(-100, 100, 0.5))
    s = np.array(walls, float)
    dx, dy = np.cos(th + a)[:, None], np.sin(th + a)[:, None]
    ex, ey = s[:, 2] - s[:, 0], s[:, 3] - s[:, 1]
    with np.errstate(divide="ignore", invalid="ignore"):
        den = dx * ey - dy * ex
        t = ((s[:, 0] - lx) * ey - (s[:, 1] - ly) * ex) / den
        u = ((s[:, 0] - lx) * dy - (s[:, 1] - ly) * dx) / den
        d = np.where((np.abs(den) > 1e-12) & (t > 0) & (u >= 0) & (u <= 1), t, np.inf).min(1)
    d = d + np.random.default_rng(seed).normal(0, noise, len(d))
    k = d < 6
    return np.c_[LIDAR[0] + d[k] * np.cos(a[k]), d[k] * np.sin(a[k])]


def off(place, pose):
    return math.hypot(place.x - pose[0], place.y - pose[1]), abs(math.remainder(place.th - pose[2], 2 * math.pi))


def turn(walls, pose, n=12):
    poses = [(pose[0], pose[1], pose[2] - 2 * math.pi * (1 - i / n)) for i in range(n + 1)]
    return join_scans([scan(walls, q, seed=i) for i, q in enumerate(poses)], poses, LIDAR)


@pytest.fixture(scope="module")
def house():
    return drawn(HOUSE)


@pytest.mark.parametrize("pose", [(-1.5, -1.0, 0.3), (2.2, 0.3, 2.0), (-1.2, 1.8, -2.5)])
def test_whole_turn_finds_the_place(house, pose):
    points, origins = turn(HOUSE, pose)
    r = house.search(points, origins, turned=True)
    assert r.found and MIN_PERCENT <= r.percent <= MAX_PERCENT
    metres, rad = off(r.place, pose)
    assert metres < 0.10 and rad < math.radians(3)


def test_one_scan_standing_still_finds_the_place(house):
    pose = (-1.5, -1.0, 0.3)
    r = house.search(scan(HOUSE, pose), LIDAR)
    assert r.found and off(r.place, pose)[0] < 0.10


@pytest.mark.parametrize("walls,pose", [(EMPTY, (1.0, 0.5, 0.4)), (CORRIDOR, (1.0, 0.1, 0.1))])
def test_places_that_look_the_same_are_not_a_position(walls, pose):
    loc = drawn(walls)
    for r in (loc.search(scan(walls, pose), LIDAR), loc.search(*turn(walls, pose), turned=True)):
        assert not r.found and r.place is None and r.percent < MIN_PERCENT and "cannot find" in r.why


@pytest.mark.parametrize("pose", [(0.0, 0.0, 0.3), (-1.0, -3.0, 1.5), (1.0, 3.0, -2.0)])
def test_another_house_is_not_found(house, pose):
    r = house.search(*turn(OTHER, pose), turned=True)
    assert not r.found and r.place is None


def test_near_where_a_person_put_it(house):
    pose = (2.2, 0.3, 2.0)
    r = house.search(scan(HOUSE, pose), LIDAR, near=(2.6, 0.0, 1.7, 0.8, math.radians(30)))
    best = r.place or house.search(*turn(HOUSE, pose), near=(2.6, 0.0, 1.7, 0.8, math.radians(30)), turned=True).place
    assert best is not None and off(best, pose)[0] < 0.10


def test_too_few_points_and_bad_ones(house):
    assert not house.search([], LIDAR).found
    r = house.search([[math.nan, 1.0], [math.inf, 0.0], [1.0, 0.0]], LIDAR)
    assert not r.found and r.points == 1 and "too little" in r.why


def test_a_map_with_no_free_floor():
    r = Locator(np.full((40, 40), -1, np.int8), RES, 0, 0).search(scan(EMPTY, (0, 0, 0)), LIDAR)
    assert not r.found and "no free floor" in r.why


def test_percent():
    assert percent_of(1.0, 0.4, 0.15, True) > 95 > 60 > percent_of(1.0, 0.0, 0.15, True)
    assert percent_of(0.64, 0.4, 0.15, False) < MIN_PERCENT          # matches too little, however unlike the rest
    assert percent_of(1.0, 0.07, 0.15, False) < MIN_PERCENT          # another place looks the same
    assert percent_of(1.0, 9.0, 9.0, True) <= MAX_PERCENT
    assert percent_of(0.0, -1.0, -1.0, False) >= 0


def test_wall_distance():
    g = np.zeros((21, 21), bool)
    g[10, 10] = True
    d = wall_distance(g, 0.05)
    assert d[10, 10] == 0 and d[10, 14] == pytest.approx(0.2) and d[13, 14] == pytest.approx(0.25)
    assert d[0, 0] == pytest.approx(0.6)
