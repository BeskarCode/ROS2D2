# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""face_frontal (components/r2_detect/face_pose.c), built on the PC. Points in the detector's order:
left eye, left mouth corner, nose, right eye, right mouth corner (x, y each)."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cbuild import build, run   # noqa: E402


@pytest.fixture(scope="module")
def cli(tmp_path_factory):
    return build(tmp_path_factory.mktemp("c"), "pose_cli",
                 ["pose_cli.c", "../components/r2_detect/face_pose.c"])


def frontal(cli, nose, tol=0.25, eyes_y=100, mouth_y=160):
    # eyes 100 px apart (x 100 and 200), mouth corners 60 px apart
    kp = [100, eyes_y, 120, mouth_y, nose[0], nose[1], 200, eyes_y, 180, mouth_y]
    return int(run(cli, [tol] + kp))


def test_straight_face(cli):
    assert frontal(cli, (150, 130)) == 1


def test_nose_shifted_sideways(cli):
    assert frontal(cli, (190, 130)) == 0     # 40 px = 0.4 x eye distance
    assert frontal(cli, (170, 130)) == 1     # 0.2 x eye distance, inside 0.25
    assert frontal(cli, (170, 130), tol=0.1) == 0


def test_nose_above_the_eye_line(cli):
    assert frontal(cli, (150, 90)) == 0


def test_nose_below_the_mouth_line(cli):
    assert frontal(cli, (150, 170)) == 0


def test_eyes_on_top_of_each_other(cli):
    kp = [100, 100, 100, 160, 100, 130, 100, 100, 100, 160]
    assert int(run(cli, [0.25] + kp)) == 0
