# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""v3 main face: flat, the board 14 mm behind it, a bay over each group of connectors so every Dupont plugs
in from outside, no sensor slot, no connector names, a second top insert."""
import pytest

from scad import HERE, echo_values, is_empty


@pytest.fixture(scope="module")
def lay():
    return echo_values("echo_layout")


def test_box_is_narrower(lay):
    assert lay["W"] == pytest.approx(64, abs=0.01)          # v4: +2 for the Pico board 2 mm off the face (micro-USB air)
    assert lay["pico_gap"] == pytest.approx(16, abs=0.01)


@pytest.mark.parametrize("leds", [0, 1])
def test_dupont_plugs_pass_through_their_bays(leds):
    # every mated Dupont housing, from the board out through the face and 20 mm beyond: nothing of the face
    assert is_empty("check_bay_vs_dupont", {"leds": leds})


def test_bays_leave_pinch_room():
    # 2.5 mm on both long sides of every housing, from outside down to 3 mm into the box: free for the fingers
    assert is_empty("check_bay_vs_pinch")


def test_bays_keep_the_led_tubes_whole():
    assert is_empty("check_bay_vs_tubes")


def test_bays_keep_columns_window_and_rod_guide():
    assert is_empty("check_bay_vs_keepouts")


def test_no_sensor_slot_and_no_labels():
    src = "".join(f.read_text(encoding="utf-8") for f in HERE.glob("*.scad"))
    assert "sensor_slot" not in src and "lp_label" not in src


def test_two_top_tabs(lay):
    assert lay["top_tab_y"] == [75, 20]


# --- Task 3: the board lower, a straight micro-USB ------------------------------------------------
def test_usb_room_is_a_parameter_at_30(lay):
    assert lay["pico_usb_clear"] == pytest.approx(30, abs=0.01)


def test_board_above_the_bottom_tabs(lay):
    assert lay["pico_zbot"] >= lay["wall"] + 8 + 1      # tab height 8 + 1 air


def test_straight_usb_clears_roof(lay):
    assert is_empty("check_usb_vs_shell")


@pytest.mark.parametrize("leds", [0, 1])
def test_straight_usb_clears_the_face(leds):
    assert is_empty("check_usb_vs_pared", {"leds": leds})


def test_logo_clear_of_the_usb_recess():
    assert is_empty("check_logo_vs_usb_recess")


def test_oled_window_one_mm_lower_than_v3():
    # v3 had the window 1 mm above the OLED's centre (oled_win_dz 1): printed, it sat 1 mm too high
    from scad import echo_values
    v = echo_values("echo_oled_view")
    y0, z0, y1, z1 = v["win_inner"]
    a = v["active"]
    assert (z0 + z1) / 2 == pytest.approx((a[1] + a[3]) / 2)


def test_push_rod_sticks_out_five_mm():
    # printed, the v3 rod sat 1 mm under the face; it has to stand 1 mm proud: 2 mm more outside (3 -> 5)
    from scad import echo_values
    assert echo_values("echo_v4")["rod_out"] == pytest.approx(5)


@pytest.mark.parametrize("kind", ["multi", "mono", "no_ams"])
def test_logo_keeps_a_skin(kind):
    # v3 thinned the face over the Pico's micro-USB plug: under "OS" only 0.1 mm stayed in the no-AMS variant
    assert is_empty("check_logo_skin", {"kind": kind})


def test_logo_skin_check_catches_a_recess():
    # the check is not vacuous: v3's micro-USB recess behind "OS" shows up in it
    assert not is_empty("check_logo_skin", {"kind": "no_ams", "usb_recess": 1.0})


def test_usb_plug_has_air():
    assert is_empty("check_usb_air")
