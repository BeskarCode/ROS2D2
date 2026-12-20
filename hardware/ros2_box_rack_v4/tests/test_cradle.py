# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The cradle: a base screwed to the droid's chassis; the box drops in standing, held by press ribs and snap tabs
in the lower ear pockets. The box itself does not change."""
import pytest

from scad import echo_values, is_empty, run_scad, stl_bbox


@pytest.fixture(scope="module")
def lay():
    return echo_values("echo_cradle")


# --- the frame (task 1) ---
def test_height(lay):
    lo, hi = stl_bbox(run_scad("cradle"))
    assert hi[2] - lo[2] == pytest.approx(lay["cradle_h"] + lay["cradle_floor_t"], abs=0.01)
    assert lo[2] == pytest.approx(0, abs=0.01)                          # print orientation: chassis face on the bed


def test_fit_values(lay):
    assert lay["cradle_gap"] == 0.2 and lay["cradle_rib_in"] == 0.3 and lay["cradle_h"] == 25


def test_only_ribs_and_teeth_touch_box():
    assert is_empty("check_cradle_vs_box")                              # no ribs, no teeth: free all round


def test_ribs_press(lay):
    assert len(lay["cradle_ribs"]) == 8
    assert not is_empty("check_cradle_ribs_vs_box")


def test_floor_screw_heads_free():
    assert is_empty("check_cradle_vs_floor_screws")


def test_box_sits_on_ledge():
    assert not is_empty("check_cradle_ledge_under_box")                 # the ledge is under the box's edge


def test_four_inserts_outside(lay):
    ins = lay["cradle_inserts"]
    assert len(ins) == 4
    g = lay["cradle_gap"] + lay["cradle_t"]
    for x, y in ins:                                                     # the insert never under the box's footprint
        assert (x < -g or x > lay["W"] + g) and (y < -g or y > lay["D"] + g)


def test_insert_holes_closed_on_top():
    assert is_empty("check_cradle_insert_breaks_through")
