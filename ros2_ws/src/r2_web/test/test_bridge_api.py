# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""web_console's side of web_bridge:=foxglove: which bridge it says, the node list it gives instead
of rosapi, and the topics it keeps latched for the pages: foxglove_bridge publishes what a page sends
as VOLATILE and the first message after an advertise was lost (Pi 5, 2026-12-24), so a page POSTs
a latched value to web_console, which publishes it TRANSIENT_LOCAL."""
import re
from pathlib import Path

from r2_web.bridge_api import bridge_payload, latched_message, node_names
from r2_web.rosbridge_allow import LATCHED

WWW = Path(__file__).resolve().parent.parent / "www"


def test_bridge_payload_says_which():
    assert bridge_payload("foxglove") == {"bridge": "foxglove"}
    assert bridge_payload("rosbridge") == {"bridge": "rosbridge"}
    assert bridge_payload("anything") == {"bridge": "rosbridge"}


def test_node_names_like_rosapi():
    pairs = [("fake_lidar", "/"), ("face_detector", "/cameras/cam1"), ("web_console", "/")]
    assert node_names(pairs) == {"nodes": ["/cameras/cam1/face_detector", "/fake_lidar", "/web_console"]}


def test_latched_topics_are_the_ones_the_pages_latch():
    latched = set()
    for f in WWW.glob("*.js"):
        src = f.read_text(encoding="utf-8")
        for m in re.finditer(r"(?:advertise|publish)\('([^']+)'[^;\n]*latch: true", src):
            latched.add(m.group(1))
    assert latched == set(LATCHED)


def test_a_latched_value_is_checked_before_it_is_published():
    assert latched_message({"topic": "/r2/track_mode", "msg": {"data": True}}) == (200, {"ok": True}, ("/r2/track_mode", True))
    assert latched_message({"topic": "/nav/route", "msg": {"data": "go a,b"}})[2] == ("/nav/route", "go a,b")
    for bad in ({"topic": "/r2/mode", "msg": {"data": "x"}}, {"topic": "/r2/track_mode", "msg": {"data": "yes"}},
                {"topic": "/nav/route", "msg": {"data": 3}}, {"topic": "/r2/track_mode"}, [], "x", None):
        code, body, what = latched_message(bad)
        assert code == 400 and what is None and "error" in body, bad


def test_the_page_posts_latched_values_to_the_web_server():
    src = (WWW / "rosbridge.js").read_text(encoding="utf-8")
    assert "'/api/latched'" in src
