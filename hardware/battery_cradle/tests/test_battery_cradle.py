# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The battery cradle: a frame screwed to the droid's chassis; the battery (60 x 130, lying) drops in, held by the
walls alone (no ribs), cables out of the top."""
import pytest

from scad import echo_values, is_empty, run_scad, stl_bbox


@pytest.fixture(scope="module")
def lay():
    return echo_values("echo_bat")


# --- the frame (task 1) ---
def test_values(lay):
    assert lay["bat"] == [130, 60] and lay["bat_h"] == 15 and lay["bat_gap"] == 0.3


def test_height_and_bed():
    lo, hi = stl_bbox(run_scad("battery_cradle"))
    assert hi[2] - lo[2] == pytest.approx(15 + 3, abs=0.01)
    assert lo[2] == pytest.approx(0, abs=0.01)


def test_battery_free():
    assert is_empty("check_bat_vs_battery")


def test_ledge_under_battery():
    assert not is_empty("check_bat_ledge")


def test_screws_only_past_the_ends(lay):
    s = lay["bat_screws"]
    g = lay["bat_gap"] + lay["bat_t"]
    assert len(s) == 4
    for x, y in s:
        assert x < -g or x > lay["bat"][0] + g                       # past a short end


def test_nothing_past_the_long_sides(lay):
    lo, hi = stl_bbox(run_scad("battery_cradle"))
    o = lay["bat_out"]
    assert lo[1] >= o[1] - 0.01 and hi[1] <= o[3] + 0.01               # no wider than the frame


def test_screw_holes_go_through():
    assert is_empty("check_bat_screw_through")


def test_notches_open_the_top():
    assert is_empty("check_bat_notch_low")             # nothing over the notch's bottom where the finger goes


def test_notches_keep_a_wall():
    assert not is_empty("check_bat_notch_keeps")       # the wall is still there under the notch (6 mm)


# --- test piece, drill template, build, README (task 2) ---
def test_test_ring_whole_outline(lay):
    lo, hi = stl_bbox(run_scad("battery_cradle_test"))
    o = lay["bat_out"]
    assert hi[1] - lo[1] == pytest.approx(o[3] - o[1], abs=0.01)       # both opposite long walls
    assert hi[0] - lo[0] > o[2] - o[0]                                   # both opposite short walls (+ bosses)
    assert hi[2] - lo[2] == pytest.approx(lay["bat_floor_t"] + lay["bat_ring_h"], abs=0.01) and lo[2] == pytest.approx(0, abs=0.01)


def test_template(lay):
    lo, hi = stl_bbox(run_scad("battery_cradle_drill_template"))
    assert hi[2] - lo[2] == pytest.approx(1.2, abs=0.01)
    assert is_empty("check_bat_template_holes")


def test_build_parts():
    import build
    assert build.PRINT_PARTS == ["battery_cradle", "battery_cradle_test", "battery_cradle_drill_template"]


@pytest.mark.parametrize("name,words", [
    ("README.md", ["battery_cradle.stl", "battery_cradle_test.stl", "battery_cradle_drill_template.stl", "bat_gap", "M3 × 12", "from above"]),
    ("README_es.md", ["battery_cradle.stl", "battery_cradle_test.stl", "battery_cradle_drill_template.stl", "bat_gap", "M3 × 12", "desde arriba"])])
def test_readme(name, words):
    import pathlib
    md = (pathlib.Path(__file__).resolve().parent.parent / name).read_text(encoding="utf8")
    for w in words:
        assert w in md, w
