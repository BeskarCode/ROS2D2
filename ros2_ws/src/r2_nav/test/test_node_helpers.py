# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import json

from r2_nav.nav_core import Decision, clamp_param, parse_path_goal, ramp, state_json


def test_ramp():
    assert ramp(0.0, 1.0, 0.05) == 0.05
    assert ramp(0.3, 0.0, 0.05) == 0.25
    assert ramp(0.1, 0.12, 0.05) == 0.12


def test_param_clamped():
    assert clamp_param("max_speed", 5) == 0.4
    assert clamp_param("max_turn_deg", 90) == 34
    assert clamp_param("give_up_after", 0) == 1
    assert clamp_param("on_blocked", "wait") == "wait"


def test_state_json():
    d = Decision(v=0.2, w=-0.1, state="going", why="x", heading=0.3, tries=1, stops={"tof_front": 0.32})
    j = json.loads(state_json(d, (2.0, 1.0), heading_odom=1.2, filtered={"tof_front": None}, raw={"tof_front": 0.5}))
    for k in ("state", "why", "v", "w", "heading", "tries", "goal", "stops", "filtered", "raw"):
        assert k in j
    assert j["goal"] == [2.0, 1.0] and j["filtered"]["tof_front"] is None and j["heading"] == 1.2
    assert json.loads(state_json(d, None, None, {}, {}))["goal"] is None
    # when it was published (Pi wall clock), so the console can tell old news from current
    assert json.loads(state_json(d, None, None, {}, {}, stamp=1796650000.123456))["stamp"] == 1796650000.123
    assert json.loads(state_json(d, None, None, {}, {}))["stamp"] is None
    # which kind of goal it follows: odom (/nav/goal) or a map plan (/nav/path_goal)
    assert json.loads(state_json(d, None, None, {}, {}))["goal_source"] == "odom"
    assert json.loads(state_json(d, (1.0, 0.0), None, {}, {}, goal_source="map"))["goal_source"] == "map"


def test_parse_path_goal():
    assert parse_path_goal('{"x": 1, "y": 2, "remaining": 3, "final": false}') == {"x": 1.0, "y": 2.0, "remaining": 3.0, "final": False}
    assert parse_path_goal('{"x": "nan"}') is None and parse_path_goal("[") is None
    for bad in ('{"x": NaN, "y": 0, "remaining": 1, "final": false}', '{"x": 1, "y": 0, "remaining": Infinity, "final": true}',
                '{"x": 1, "y": 0, "remaining": 1, "final": 1}', '{"x": true, "y": 0, "remaining": 1, "final": true}',
                '{"x": 1, "y": 0, "remaining": -1, "final": true}', '{"x": 1, "y": 0, "final": true}', '7', ''):
        assert parse_path_goal(bad) is None, bad


def test_navigator_silent_in_other_mode():
    from r2_nav.modes import drives_in
    assert drives_in("follow", "goto") is False
    assert drives_in("goto", "goto") is True
    assert drives_in(None, "goto") is True      # an old bridge never says the mode: it is goto
    assert drives_in("", "goto") is False


def test_follow_silent_in_other_mode():
    from r2_nav.modes import drives_in
    assert drives_in("goto", "follow") is False
    assert drives_in("follow", "follow") is True
    assert drives_in(None, "follow") is False
    assert drives_in("", "follow") is False


def test_course_fresh():
    from r2_nav.nav_core import course_fresh
    assert not course_fresh(None, 10.0, 2.0)               # no course yet: stand still
    assert course_fresh((9.0, 0.5), 10.0, 2.0)
    assert not course_fresh((7.5, 0.5), 10.0, 2.0)         # the wander node went quiet


def _faces_msg(classes_per_face, cx=0.75, w=640, h=480):
    """A Detection2DArray look-alike (vision_msgs is not installed off the Pi)."""
    from types import SimpleNamespace as N
    dets = []
    for classes in classes_per_face:
        dets.append(N(bbox=N(center=N(position=N(x=cx * w, y=0.5 * h)), size_x=0.1 * w),
                      results=[N(hypothesis=N(class_id=c)) for c in classes]))
    return N(detections=dets)


def test_faces_from_msg():
    from r2_nav.come_inputs import faces_from_msg
    f = faces_from_msg(_faces_msg([["face", "frontal"]]), 5.0, 640, 480, 0.0, 50.0, 20.0)[0]
    assert f[0] == 5.0 and abs(f[1] - 32.5) < 1e-6 and abs(f[2] - 0.1) < 1e-9
    assert f[3] is True and abs(f[4] - 0.75) < 1e-9 and abs(f[5] - 0.5) < 1e-9
    assert faces_from_msg(_faces_msg([["face"]]), 0, 640, 480, 0.0, 50.0, 20.0)[0][3] is False
    assert faces_from_msg(_faces_msg([["face", "frontal_unknown"]]), 0, 640, 480, 0.0, 50.0, 20.0)[0][3] is None
    assert faces_from_msg(_faces_msg([["face"]]), 0, 0, 480, 0.0, 50.0, 20.0) == []     # no picture size yet


def test_faces_for_comer_needs_a_fresh_dome_angle():
    from r2_nav.come_inputs import faces_for_comer
    faces = [(5.0, 10.0, 0.1, True, 0.5, 0.5)]
    assert faces_for_comer(faces, 4.5, 5.0) == (faces, None)
    assert faces_for_comer(faces, 3.9, 5.0) == ([], "no dome angle")      # the dome tracker stopped
    assert faces_for_comer(faces, None, 5.0) == ([], "no dome angle")     # never came


def _hands_msg(hands, w=1280, h=960):
    """hands: [(cx, cy, bw, gesture, gscore, score)] in fractions; class_ids gesture first, then "hand"."""
    from types import SimpleNamespace as N
    dets = []
    for cx, cy, bw, gesture, gscore, score in hands:
        dets.append(N(bbox=N(center=N(position=N(x=cx * w, y=cy * h)), size_x=bw * w),
                      results=[N(hypothesis=N(class_id=gesture, score=gscore)),
                               N(hypothesis=N(class_id="hand", score=score))]))
    return N(detections=dets)


def test_hands_from_msg():
    from r2_nav.come_inputs import hands_from_msg
    hs = hands_from_msg(_hands_msg([(0.25, 0.5, 0.05, "like", 0.93, 0.8)]), 7.0, 1280, 960)
    assert len(hs) == 1
    t, cx, cy, bw, gesture, gscore = hs[0]
    assert t == 7.0 and abs(cx - 0.25) < 1e-9 and abs(cy - 0.5) < 1e-9 and abs(bw - 0.05) < 1e-9
    assert gesture == "like" and abs(gscore - 0.93) < 1e-9
    assert hands_from_msg(_hands_msg([(0.2, 0.5, 0.05, "like", 0.9, 0.8)]), 0, 0, 960) == []   # no size yet


def test_gesture_state_json():
    from r2_nav.gesture_core import state_json
    out = {"state": "holding", "gesture": "like", "held": 0.3, "need": 0.7, "fire": None}
    j = json.loads(state_json(out, last="ok -> combo:DOME_UP", why="", camera="cam1"))
    assert j == {"state": "holding", "gesture": "like", "held": 0.3, "need": 0.7,
                 "last": "ok -> combo:DOME_UP", "why": "", "camera": "cam1"}
    j = json.loads(state_json({"state": "fired", "gesture": "ok", "held": 0.7, "need": 0.7,
                               "fire": {"face": (1, 2, 3, 4, 5, 6)}}, last="", why="pad busy"))
    assert j["why"] == "pad busy" and "fire" not in j


def _live_params(**values):
    """NavigatorNode._on_params on a stand-in node: (successful, reason)."""
    import pytest
    pytest.importorskip("rclpy")
    from types import SimpleNamespace
    from r2_nav.nav_core import parse_nav
    from r2_nav.navigator_node import NavigatorNode
    node = SimpleNamespace(cfg=parse_nav(""), nav=SimpleNamespace(reconfigure=lambda **kw: None))
    r = NavigatorNode._on_params(node, [SimpleNamespace(name=k, value=v) for k, v in values.items()])
    return r.successful, r.reason


def test_live_turn_room_stays_wider_than_the_body():
    ok, why = _live_params(turn_room=0.25)                  # half_width 0.36 by default
    assert not ok and "turn_room" in why and "half_width" in why
    assert _live_params(half_width=0.45)[0] is False         # turn_room 0.4 would be narrower than the body
    assert _live_params(half_width=0.30, turn_room=0.3)[0] is True


def test_live_safety_radius_stays_wider_than_the_body():
    ok, why = _live_params(safety_radius=0.35)               # half_width 0.36 by default
    assert not ok and "safety_radius" in why
