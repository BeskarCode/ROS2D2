# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The cradle: a base screwed to the droid's chassis; the box drops in standing, centred by ribs and held by snap tabs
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
    assert lay["cradle_gap"] == 0.4 and lay["cradle_rib_in"] == 0 and lay["cradle_h"] == 25


def test_only_ribs_and_teeth_touch_box():
    assert is_empty("check_cradle_vs_box")                              # no ribs, no teeth: free all round


def test_ribs_centre_without_press(lay):               # printed with 0.3 of press per side the box did not go in
    assert len(lay["cradle_ribs"]) == 8
    assert is_empty("check_cradle_ribs_vs_box")


def test_floor_screw_heads_free():
    assert is_empty("check_cradle_vs_floor_screws")


def test_box_sits_on_ledge():
    assert not is_empty("check_cradle_ledge_under_box")                 # the ledge is under the box's edge


def test_screws_only_front_and_back(lay):
    s = lay["cradle_screws"]
    g = lay["cradle_gap"] + lay["cradle_t"]
    assert len(s) == 4
    for x, y in s:
        assert y < -g or y > lay["D"] + g                                # past the front or the back, never the sides


def test_no_wider_than_the_frame(lay):
    lo, hi = stl_bbox(run_scad("cradle"))
    o = lay["cradle_out"]
    assert lo[0] >= o[0] - 0.01 and hi[0] <= o[2] + 0.01                 # nothing past the sides (x)


def test_screw_holes_go_through():
    assert is_empty("check_cradle_screw_through")


def test_bosses_clear_tabs_and_lips():
    assert is_empty("check_cradle_bosses_vs_tabs")


# --- the snap tabs (task 2) ---
def test_three_tabs(lay):
    sites = lay["cradle_tab_sites"]
    assert len(sites) == 3 and all(s[1] == "vertical" for s in sites)
    assert [s[0] for s in sites].count("front") == 2


@pytest.mark.parametrize("k", range(3))
def test_tooth_inside_pocket(k):
    assert is_empty("check_cradle_tooth_in_pocket", {"tk": k})     # the tooth, inside the box's outline, only in the pocket


def test_tooth_retains(lay):
    lo, hi = lay["cradle_tooth_z"]
    pocket_lo = lay["ear_e"] - lay["ear_fit"]
    assert lo >= pocket_lo + 0.2                                     # flat underside above the pocket's lower edge
    assert hi <= pocket_lo + lay["ear_plate"][0]                     # under its upper edge
    assert lay["cradle_tooth"] < lay["ear_pocket_t"]                 # never bottoms in the pocket


def test_tabs_cut_free():
    assert is_empty("check_cradle_tab_free")                         # slots all round but the top: nothing joins the tab's sides/bottom


def test_tab_strain(lay):
    assert lay["cradle_tab_strain"] <= 0.02


def test_teeth_touch_box():
    assert not is_empty("check_cradle_teeth_vs_box")


# --- the back under the Pi's jacks (task 3) ---
@pytest.mark.parametrize("model", ["pi4", "pi5"])
def test_pi_frame_and_plugs_free(model):
    assert is_empty("check_cradle_vs_pi_frame", {"model": model})   # the frame (flange + screw heads) and the plugged jacks


def test_back_gap_under_plugs(lay):
    assert lay["cradle_back_plug_gap"] >= 5


def test_back_low_stretch_misses_tab(lay):
    lo, hi = lay["cradle_back_low_x"]
    for s in lay["cradle_tab_sites"]:
        if s[0] == "back":
            assert s[2] + lay["ear_plate"][1] + 1 < lo                  # the back tab keeps its full-height wall


# --- test piece, drill template, build and guide (task 4) ---
def test_test_piece_small():
    lo, hi = stl_bbox(run_scad("cradle_test"))
    assert hi[0] - lo[0] <= 50 and hi[1] - lo[1] <= 50
    assert lo[2] == pytest.approx(0, abs=0.01)


def test_test_piece_has_tab_and_rib():
    assert not is_empty("check_cradle_test_has_tooth")
    assert not is_empty("check_cradle_test_has_rib")


def test_template_holes_match(lay):
    assert is_empty("check_cradle_template_holes")


def test_template_thin():
    lo, hi = stl_bbox(run_scad("cradle_drill_template"))
    assert hi[2] - lo[2] == pytest.approx(1.2, abs=0.01)


def test_build_exports_cradle_parts():
    import build
    for p in ("cradle", "cradle_test", "cradle_drill_template"):
        assert p in build.PRINT_PARTS


@pytest.mark.parametrize("lang,words", [
    ("es", ["cradle.stl", "cradle_test.stl", "cradle_drill_template.stl", "orejas de abajo", "cradle_rib_in", "cradle_tooth"]),
    ("en", ["cradle.stl", "cradle_test.stl", "cradle_drill_template.stl", "lower ears", "cradle_rib_in", "cradle_tooth"])])
def test_guide_explains_cradle(tmp_path, lang, words):
    from build_docs import fastener_table, write_guide
    f = tmp_path / "g.md"
    write_guide(lang, fastener_table(), f)
    md = f.read_text(encoding="utf8")
    for w in words:
        assert w in md, w
    assert "assembly/img/cradle.png" in md


# --- final review fixes ---
def test_tabs_grow_from_the_floor():
    # print orientation: each tab stands on breakaway ties, not on air
    assert not is_empty("check_cradle_tab_ties")


def test_finger_lip_self_supporting():
    # no flat overhang under the lip outside the tab: its underside is a 45 deg slope
    assert is_empty("check_cradle_lip_flat_overhang")


def test_tooth_releases_on_a_firm_pull(lay):
    assert 20 <= lay["cradle_tooth_release"] <= 45
    assert is_empty("check_cradle_tooth_tip_low")      # the tip's underside is higher than the root's


def test_strain_worst_lever(lay):
    # lever down to the top of the tooth's vertical face (where the box's edge pushes hardest)
    assert lay["cradle_tab_strain"] <= 0.02 and lay["cradle_tab_lever"] < 16


def test_guide_blank_count_and_words():
    import build_docs
    printed = dict((p[0], p[1]) for p in build_docs.g.PRINTED)
    assert printed["ear_blank.stl"].startswith("5 tapas ciegas")
    es = [s for s in build_docs.STEPS if s["n"] == 8][0]["es"]["text"]
    cradle_es = es.split("**Con la base")[1]
    assert "lengüeta" not in cradle_es and "pestañas" in cradle_es and "cúter" in cradle_es
    assert "lateral de la tapa" in cradle_es and "en el chasis" in cradle_es
    assert "M3 × 12" in cradle_es and "desde arriba" in cradle_es and "desde abajo" not in cradle_es
    en = [s for s in build_docs.STEPS if s["n"] == 8][0]["en"]["text"].split("**With the cradle")[1]
    assert "M3 × 12" in en and "from above" in en and "from below" not in en
