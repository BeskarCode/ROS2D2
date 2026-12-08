# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Gestures: faces searched in overlapping tiles as well as on the whole picture (face_tiles.c).

The face detector shrinks whatever it gets to 160 x 120: on the whole 1280 x 960 picture a face at
2 m is ~10 px there, too small. A tile 60 % of the picture makes it ~1.7x bigger."""

import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from cbuild import build, run   # noqa: E402


@pytest.fixture(scope="module")
def cli(tmp_path_factory):
    return build(tmp_path_factory.mktemp("c"), "tiles_cli", ["tiles_cli.c", "../components/r2_detect/face_tiles.c"])


def tiles(cli, w, h):
    return [tuple(int(v) for v in l.split()) for l in run(cli, ["tiles", w, h]).splitlines()]


def merge(cli, *boxes):
    args = ["merge"] + [str(v) for b in boxes for v in b]
    return [tuple(float(v) if "." in v else int(v) for v in l.split()) for l in run(cli, args).splitlines()]


def test_four_tiles_cover_the_picture_and_overlap(cli):
    t = tiles(cli, 1280, 960)
    assert len(t) == 4
    assert all(w == 768 and h == 576 for _, _, w, h in t)
    assert sorted((x, y) for x, y, _, _ in t) == [(0, 0), (0, 384), (512, 0), (512, 384)]
    # every pixel is in a tile, and a face up to 256 px wide is whole in one of them (the overlap)
    for px in (0, 511, 512, 767, 1279):
        for py in (0, 383, 575, 959):
            assert any(x <= px < x + w and y <= py < y + h for x, y, w, h in t)


def test_tiles_for_a_portrait_picture_stay_inside(cli):
    for x, y, w, h in tiles(cli, 960, 1280):
        assert x >= 0 and y >= 0 and x + w <= 960 and y + h <= 1280
        assert w % 2 == 0 and h % 2 == 0


def test_the_same_face_found_twice_is_kept_once_with_the_best_score(cli):
    whole = (600, 300, 60, 72, 0.55, 0)
    tile = (602, 298, 58, 74, 0.81, 1)
    assert merge(cli, whole, tile) == [(602, 298, 58, 74, 0.81, 1)]


def test_two_people_stay_two_biggest_first(cli):
    a = (100, 100, 40, 48, 0.9, 1)
    b = (800, 200, 90, 100, 0.7, 0)
    assert merge(cli, a, b) == [(800, 200, 90, 100, 0.7, 0), (100, 100, 40, 48, 0.9, 1)]


def test_a_face_cut_by_a_tile_edge_is_not_a_second_face(cli):
    whole = (500, 300, 120, 140, 0.8, 1)
    half = (500, 300, 60, 140, 0.6, 0)      # the left tile saw only its left half
    assert merge(cli, whole, half) == [(500, 300, 120, 140, 0.8, 1)]
