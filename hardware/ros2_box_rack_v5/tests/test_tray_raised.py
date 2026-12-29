# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The raised tray: foam all round the box, 40 mm over the droid's floor, 25 mm off the wall, the box either way round."""
import re

import pytest

from scad import is_empty, run_scad, stl_bbox


def test_size():
    lo, hi = stl_bbox(run_scad("tray_raised"))
    assert [hi[k] - lo[k] for k in range(3)] == pytest.approx([64 + 12 + 25, 95 + 12 + 18, 40 + 3 + 25], abs=0.01)
    assert lo[2] == pytest.approx(0, abs=0.01)


@pytest.mark.parametrize("part", ["check_tray_vs_box", "check_tray_free_zone", "check_tray_driver", "check_tray_screws"])
def test_free(part):
    assert is_empty(part)


@pytest.mark.parametrize("turned", [0, 1])
def test_meter_free_either_way(turned):
    assert is_empty("check_tray_vs_meter", {"tk": turned})


@pytest.mark.parametrize("turned", [0, 1])
@pytest.mark.parametrize("model", ["pi4", "pi5"])
def test_pi_jacks_free_either_way(turned, model):
    assert is_empty("check_tray_vs_pi_frame", {"tk": turned, "model": model})


def test_one_piece(part="tray_raised"):
    v = re.findall(r"vertex (.*)", run_scad(part).read_text())
    parent = {}

    def find(a):
        while parent.setdefault(a, a) != a:
            a = parent[a]
        return a
    for k in range(0, len(v), 3):
        parent[find(v[k])] = find(v[k + 1])
        parent[find(v[k + 1])] = find(v[k + 2])
    assert len({find(a) for a in list(parent)}) == 1
