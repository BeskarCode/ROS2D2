# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The square around the biggest face where the gestures search looks for hands (hand_crop.c):
always inside the picture and never bigger than the buffer it is copied into."""

import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from cbuild import build, run   # noqa: E402


@pytest.fixture(scope="module")
def cli(tmp_path_factory):
    return build(tmp_path_factory.mktemp("c"), "crop_cli", ["crop_cli.c", "../components/r2_detect/hand_crop.c"])


def crop(cli, *a):
    return tuple(int(v) for v in run(cli, [str(x) for x in a]).split())


def inside(side, x0, y0, w, h):
    return 0 <= x0 and 0 <= y0 and x0 + side <= w and y0 + side <= h


def test_four_face_widths_centred_on_the_face(cli):
    assert crop(cli, 600, 400, 100, 120, 1280, 960, 960) == (400, 450, 260)


def test_small_face_gets_the_minimum_and_a_corner_face_is_clamped(cli):
    side, x0, y0 = crop(cli, 0, 0, 20, 20, 1280, 960, 960)
    assert side == 224 and (x0, y0) == (0, 0)
    side, x0, y0 = crop(cli, 1250, 930, 30, 30, 1280, 960, 960)
    assert side == 224 and inside(side, x0, y0, 1280, 960)


def test_portrait_picture_never_reads_past_a_row(cli):
    """rotate 90/270: the picture is 960 x 1280; a big face must not give a square wider than 960."""
    side, x0, y0 = crop(cli, 300, 500, 300, 360, 960, 1280, 960)
    assert side == 960 and inside(side, x0, y0, 960, 1280)


def test_never_bigger_than_the_buffer(cli):
    """The buffer was made for a smaller picture: the square fits in it."""
    side, x0, y0 = crop(cli, 300, 300, 300, 300, 1280, 960, 720)
    assert side == 720 and inside(side, x0, y0, 1280, 960)
    assert crop(cli, 10, 10, 50, 50, 1280, 960, 100)[0] == 0      # not even the minimum: no search
