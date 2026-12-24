import json

import numpy as np

from r2_vision.color_marker import Marker
from r2_vision.color_marker import ColorModel
from r2_vision.marker_logic import (camera_jobs, color_controls, colour_on_camera_result, detect_value,
                                   frontal_pct, marker_json, parse_pick, pick_result, preview_live, wants_video)


def orange_picture():
    img = np.full((120, 160, 3), 90, np.uint8)
    img[40:80, 60:100] = (0, 128, 255)   # BGR orange
    return img


def test_wants_video():
    assert wants_video("follow", False) and wants_video("", True) and wants_video("goto", True)
    assert not wants_video("", False) and not wants_video("patrol", False)


def test_wants_video_colour_on_camera():
    """The camera finds the colour itself: only the console preview needs its video."""
    assert not wants_video("follow", False, color_on_camera=True)
    assert wants_video("follow", True, color_on_camera=True)
    assert wants_video("follow", False, color_on_camera=False)


def test_detect_value():
    assert detect_value("", "follow", True) == 2
    assert detect_value("follow", "", True) == 1
    assert detect_value("follow", "goto", True) == 1
    assert detect_value("goto", "follow", True) == 2
    assert detect_value("goto", "patrol", True) is None
    assert detect_value("follow", "follow", True) is None
    assert detect_value("", "follow", False) is None


def test_frontal_pct():
    assert frontal_pct(0.25) == 25 and frontal_pct(0.05) == 5 and frontal_pct(0.5) == 50
    assert frontal_pct(0.01) == 5 and frontal_pct(0.9) == 50          # the firmware takes 5-50


def test_camera_jobs_entering_and_leaving_come():
    def jobs(old, new, follow_cam="cam1", come_cam="cam1", on=True):
        return camera_jobs(old, new, follow_cam, on, come_cam, on, 0.25)
    assert jobs("", "come") == [("come", "cam1", 25)]                              # off -> come
    assert jobs("follow", "come") == [("leave", "cam1"), ("come", "cam1", 25)]     # leave the colour first
    assert jobs("come", "follow") == [("follow", "cam1")]                          # the colour, as before
    assert jobs("come", "") == [] and jobs("come", "come") == []                   # faces already
    assert jobs("follow", "come", follow_cam="cam2") == [("leave", "cam2"), ("come", "cam1", 25)]
    assert jobs("", "come", on=False) == []                                        # a camera without /control
    assert camera_jobs("patrol", "come", "cam1", True, "cam1", True, 0.4) == [("come", "cam1", 40)]


def test_parse_pick_clamps_and_rejects():
    assert parse_pick('{"x":1.5,"y":-0.2,"hue_tol":12,"light_tol":70}') == (1.0, 0.0, 12, 70)
    assert parse_pick("nope") is None
    assert parse_pick('{"x":0.5}') is None
    assert parse_pick('{"x":NaN,"y":0.5,"hue_tol":1,"light_tol":1}') is None


def test_parse_pick_survives_overflow_and_clamps_tolerances():
    assert parse_pick('{"x":0.5,"y":0.5,"hue_tol":Infinity,"light_tol":1}') is None
    assert parse_pick('{"x":1' + "0" * 400 + ',"y":0.5,"hue_tol":12,"light_tol":70}') is None
    assert parse_pick('{"x":0.5,"y":0.5,"hue_tol":999,"light_tol":-5}') == (0.5, 0.5, 40, 10)


def test_pick_result_on_orange():
    r = pick_result(orange_picture(), 0.5, 0.5, 12, 70)
    assert r["warning"] is None and r["match"] > 0.05 and r["area"] > 0.05
    assert r["rgb"] == [255, 128, 0] and 0 <= r["h"] <= 179


def test_pick_result_corner_does_not_crash():
    r = pick_result(orange_picture(), 1.0, 1.0, 12, 70)
    assert r["rgb"] == [90, 90, 90] and r["warning"] == "too pale"


def test_marker_json():
    d = json.loads(marker_json(Marker(0.25, 0.5, 0.1), 60.0, 12.5))
    assert d["seen"] and d["bearing"] > 0 and d["area"] == 0.1 and d["t"] == 12.5
    d = json.loads(marker_json(None, 60.0, 1.0))
    assert d["seen"] is False and d["area"] == 0.0


def test_color_controls():
    assert color_controls(ColorModel(5, 200, 180, 12, 70)) == [
        ("color_h", 5), ("color_s", 200), ("color_v", 180), ("color_htol", 12), ("color_ltol", 70)]


def test_fallback_when_camera_rejects_colour():
    """An ESP32-S3 camera answers 400 to color_h: follow the colour with its video, as before,
    and only pause its faces (detect=0)."""
    assert colour_on_camera_result([True, True, True, True, True]) == (True, 2)
    assert colour_on_camera_result([False, True, True, True, True]) == (False, 0)
    assert colour_on_camera_result([]) == (False, 0)


def test_camera_jobs_entering_and_leaving_gestures():
    def jobs(old, new, cam="cam1", on=True):
        return camera_jobs(old, new, "cam1", on, "cam1", on, 0.25, gestures_cam=cam, gestures_on_camera=on)
    assert jobs("", "gestures") == [("gestures", "cam1")]
    assert jobs("gestures", "") == [("leave", "cam1")]
    assert jobs("gestures", "gestures") == []
    # leaving gestures goes out first, so the next mode's search is the last word
    assert jobs("gestures", "follow") == [("leave", "cam1"), ("follow", "cam1")]
    assert jobs("gestures", "come") == [("leave", "cam1"), ("come", "cam1", 25)]
    assert jobs("follow", "gestures") == [("leave", "cam1"), ("gestures", "cam1")]
    assert jobs("", "gestures", on=False) == []


def test_gestures_asked_again_when_its_lines_stop():
    """Final review I4: the camera rebooted (or missed detect=3): its hands stop; ask again."""
    from r2_vision.marker_logic import gestures_retry
    assert gestures_retry("gestures", True, None, 10.0, since=5.0, idle=True)        # none after 5 s
    assert not gestures_retry("gestures", True, None, 10.0, since=9.0, idle=True)    # just asked
    assert not gestures_retry("gestures", True, 9.5, 10.0, since=0.0, idle=True)     # lines arriving
    assert gestures_retry("gestures", True, 6.0, 10.0, since=0.0, idle=True)         # stopped 4 s ago
    assert not gestures_retry("gestures", True, 6.0, 10.0, since=0.0, idle=False)    # a job is running
    assert not gestures_retry("follow", True, 6.0, 10.0, since=0.0, idle=True)
    assert not gestures_retry("gestures", False, 6.0, 10.0, since=0.0, idle=True)    # no /control


def test_preview_lasts_while_the_console_keeps_asking():
    # Setup -> Modes sends /marker/preview true every second while it shows; a page that went away
    # without its false (a closed tab, a locked phone) must not keep the camera and the colour
    # finder working for nobody (35 % of a Pi 4 core, 2026-12-24)
    from r2_vision.marker_logic import PREVIEW_TTL_S
    assert PREVIEW_TTL_S == 3.0
    assert preview_live(100.0, 100.0) and preview_live(100.0, 102.9)
    assert not preview_live(100.0, 103.1)
    assert not preview_live(None, 100.0)              # never asked, or a false came


def test_the_node_lets_a_forgotten_preview_go():
    import pathlib
    t = (pathlib.Path(__file__).resolve().parents[1] / "r2_vision/color_marker_node.py").read_text(encoding="utf-8")
    wd = t[t.index("def _watchdog"):t.index("\n    def ", t.index("def _watchdog") + 10)]
    assert "preview_live(" in wd and "self._update_subscription()" in wd
