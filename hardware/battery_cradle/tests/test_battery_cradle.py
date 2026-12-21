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
    assert lay["bat"] == [130, 60] and lay["bat_h"] == 15 and lay["bat_gap"] == 0.15


def test_height_and_bed():
    lo, hi = stl_bbox(run_scad("battery_cradle"))
    assert hi[2] - lo[2] == pytest.approx(15 + 3, abs=0.01)
    assert lo[2] == pytest.approx(0, abs=0.01)


def test_battery_free():
    assert is_empty("check_bat_vs_battery")


def test_ledge_under_battery():
    assert not is_empty("check_bat_ledge")


def test_inserts_outside(lay):
    ins = lay["bat_inserts"]
    g = lay["bat_gap"] + lay["bat_t"]
    assert len(ins) == 4
    for x, y in ins:
        assert (x < -g or x > lay["bat"][0] + g) and (y < -g or y > lay["bat"][1] + g)


def test_inserts_closed_on_top():
    assert is_empty("check_bat_insert_closed")


def test_notches_open_the_top():
    assert is_empty("check_bat_notch_low")             # nothing over the notch's bottom where the finger goes


def test_notches_keep_a_wall():
    assert not is_empty("check_bat_notch_keeps")       # the wall is still there under the notch (6 mm)


# --- test piece, drill template, build, README (task 2) ---
def test_test_piece_corner():
    lo, hi = stl_bbox(run_scad("battery_cradle_test"))
    assert hi[0] - lo[0] <= 45 and hi[1] - lo[1] <= 45 and lo[2] == pytest.approx(0, abs=0.01)
    assert not is_empty("check_bat_test_wall", {"w": "long"})
    assert not is_empty("check_bat_test_wall", {"w": "short"})


def test_template(lay):
    lo, hi = stl_bbox(run_scad("battery_cradle_drill_template"))
    assert hi[2] - lo[2] == pytest.approx(1.2, abs=0.01)
    assert lay["bat_template_holes"] == lay["bat_inserts"]


def test_build_parts():
    import build
    assert build.PRINT_PARTS == ["battery_cradle", "battery_cradle_test", "battery_cradle_drill_template"]


@pytest.mark.parametrize("name,words", [
    ("README.md", ["battery_cradle.stl", "battery_cradle_test.stl", "battery_cradle_drill_template.stl", "bat_gap", "M3", "+ 5 mm"]),
    ("README_es.md", ["battery_cradle.stl", "battery_cradle_test.stl", "battery_cradle_drill_template.stl", "bat_gap", "M3", "+ 5 mm"])])
def test_readme(name, words):
    import pathlib
    md = (pathlib.Path(__file__).resolve().parent.parent / name).read_text(encoding="utf8")
    for w in words:
        assert w in md, w
