# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""web_console's side of web_bridge:=foxglove: which bridge it says, the node list it gives instead
of rosapi, and the topics it keeps latched for the pages (foxglove_bridge publishes VOLATILE)."""
import re
from pathlib import Path

from r2_web.bridge_api import bridge_payload, node_names
from r2_web.rosbridge_allow import LATCH_PREFIX, LATCHED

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


def test_latch_prefix_matches_the_page():
    src = (WWW / "wire_foxglove.js").read_text(encoding="utf-8")
    assert f"export const LATCH_PREFIX = '{LATCH_PREFIX}';" in src
