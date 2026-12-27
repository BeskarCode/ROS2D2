# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The battery meter (61 x 33 bezel, 20 deep) in the main face, centred under the OLED."""
import pytest

from scad import echo_values, is_empty, run_scad, stl_bbox


@pytest.fixture(scope="module")
def m():
    return echo_values("echo_meter")


def test_centred_on_the_face(m):
    assert m["meter_c"][0] == pytest.approx(m["D"] / 2)


def test_bezel_between_the_edge_and_the_oled(m):
    assert m["bezel_z"][0] >= 3 and m["oled_z0"] - m["bezel_z"][1] >= 3


def test_depth_to_the_divider(m):
    assert m["room"] >= 20 + 3                     # the meter + its wires


@pytest.mark.parametrize("leds", [0, 1])
def test_meter_clear_of_the_face(leds):
    assert is_empty("check_meter_vs_pared", {"leds": leds})


def test_meter_clear_of_base_and_ghosts():
    assert is_empty("check_meter_vs_base")
    assert is_empty("check_meter_vs_ghosts")


def test_clip_lands():
    assert is_empty("check_meter_clip_pockets")            # thinned behind both clips...
    assert not is_empty("check_meter_clip_lip")            # ...with a lip left for them to hook on


def test_moved_tab_and_base_hole_match():
    assert is_empty("check_tab_screws_vs_base")
    assert is_empty("check_tab_screws_vs_pared")
    assert is_empty("check_base_vs_pared")


def test_cradle_shows_the_meter():
    assert is_empty("check_cradle_vs_meter")


def test_test_piece():
    lo, hi = stl_bbox(run_scad("meter_test"))
    assert lo[2] == pytest.approx(0, abs=0.01) and hi[2] == pytest.approx(2.5, abs=0.01)
    assert hi[0] - lo[0] <= 80 and hi[1] - lo[1] <= 80
