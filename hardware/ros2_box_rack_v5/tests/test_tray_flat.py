# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The flat tray: 1 mm free per side round the box and no tabs, right on the chassis, no pedestal nor overhang, the box either way round."""
import pytest

from scad import is_empty, run_scad, stl_bbox
from test_tray_raised import test_one_piece as _one_piece


def test_size():                                       # past the sides: only 1 mm of play and the 3 mm walls
    lo, hi = stl_bbox(run_scad("tray_flat"))
    assert [hi[k] - lo[k] for k in range(3)] == pytest.approx([64 + 8, 95 + 8 + 20, 7 + 25], abs=0.01)
    assert lo[2] == pytest.approx(0, abs=0.01)


@pytest.mark.parametrize("part", ["check_flat_vs_box", "check_flat_driver", "check_flat_screws", "check_flat_heads_vs_box", "check_flat_strap"])
def test_free(part):
    assert is_empty(part)


@pytest.mark.parametrize("turned", [0, 1])
def test_meter_free_either_way(turned):
    assert is_empty("check_flat_vs_meter", {"tk": turned})


@pytest.mark.parametrize("turned", [0, 1])
@pytest.mark.parametrize("model", ["pi4", "pi5"])
def test_pi_jacks_free_either_way(turned, model):
    assert is_empty("check_flat_vs_pi_frame", {"tk": turned, "model": model})


def test_one_piece():
    _one_piece("tray_flat")
