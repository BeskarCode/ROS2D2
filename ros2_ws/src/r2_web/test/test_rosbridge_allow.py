# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Every ROS name the pages use must be in rosbridge's allow list (r2_web/rosbridge_allow.py):
rosbridge refuses the rest without a word, and the page would just stop working on the Pi."""
import re
from fnmatch import fnmatchcase
from pathlib import Path

from r2_web.rosbridge_allow import (EXTENSIONS, PUBLISH, SERVICES, SUBSCRIBE, glob_string, launch_arguments,
                                    node_parameters, supported, version_of)

ROOT = Path(__file__).resolve().parent.parent
WWW = ROOT / "www"

# names in the pages that do not go through rosbridge, and why
NOT_ROSBRIDGE = {
    "/cameras/*/faces/image": "web_video_server URL",
    "/cameras/*/image_raw": "web_video_server URL",
    "/fake_lidar": "node name compared with /rosapi/nodes",
    "/sim_world": "node name compared with /rosapi/nodes",
    "/api/bridge": "web server route (which bridge)",
    "/api/nodes": "web server route (the node list with foxglove_bridge)",
    "/api/latched": "web server route (a latched value with foxglove_bridge)",
    "/api/lichtblick": "web server route (whether this Pi can show R2 live in Lichtblick)",
}
# names built from two templates: what they stand for
DYNAMIC = {}           # e.g. {("x.js", "/cameras/*/*"): ["/cameras/*/faces", "/cameras/*/camera_info"]}

LITERAL = re.compile(r"'([^'\n]*)'|`([^`]*)`")
ROS_NAME = re.compile(r"^/[A-Za-z_][\w${}.]*(?:/[\w${}.]+)*$")


def _names_in(text):
    for m in LITERAL.finditer(text):
        s = m.group(1) if m.group(1) is not None else m.group(2)
        if ROS_NAME.match(s):
            yield re.sub(r"\$\{[^}]*\}", "*", s), text.count("\n", 0, m.start())


def _sources():
    for f in sorted(WWW.glob("*.js")):
        yield f.name, f.read_text(encoding="utf-8")


def www_names():
    return sorted({(f, n) for f, text in _sources() for n, _ in _names_in(text)})


def published_names():
    """A ROS literal on a line that publishes or advertises, or in padlink.js's TOPICS line."""
    out = set()
    for f, text in _sources():
        for line in text.splitlines():
            if re.search(r"\bpublish\(|\badvertise\(", line) or (f == "padlink.js" and "TOPICS" in line):
                for n, _ in _names_in(line):
                    out.add((f, n))
    return sorted(out)


def _all_patterns():
    ext = [p for e in EXTENSIONS.values() for k in ("publish", "subscribe", "services") for p in e[k]]
    return list(PUBLISH + SUBSCRIBE + SERVICES) + ext


def covered(f, n):
    if n in NOT_ROSBRIDGE:
        return True
    if (f, n) in DYNAMIC:
        return all(covered(f, x) for x in DYNAMIC[(f, n)])
    pats = _all_patterns()
    if any(fnmatchcase(n, p) for p in pats):
        return True
    return n + "/set_parameters" in pats or n + "/get_parameters" in pats


def test_every_ros_name_in_www_is_allowed():
    missing = [(f, n) for f, n in www_names() if not covered(f, n)]
    assert missing == []


def test_unknown_template_fails_closed():
    assert not covered("x.js", "/cameras/*")          # a bare prefix is not a topic
    assert not covered("x.js", "/foot/cmd_vel")       # what the nav page only shows as text


def test_published_names_are_in_publish():
    pats = PUBLISH + EXTENSIONS["map"]["publish"]
    assert [n for f, n in published_names() if not any(fnmatchcase(n, p) for p in pats)] == []


def test_the_map_extension_has_the_console_names():
    assert EXTENSIONS["map"] == {"subscribe": ("/map", "/map_nav/state", "/locate/state"),
                                 "publish": ("/map_nav/cmd", "/nav/route", "/locate/cmd"), "services": ()}
    assert "/nav/goal" in PUBLISH and EXTENSIONS["nav2"] == {"publish": (), "subscribe": (), "services": ()}


def test_tables_have_no_stale_entries():
    names = {n for _, n in www_names()}
    assert set(NOT_ROSBRIDGE) <= names and {n for _, n in DYNAMIC} <= names
    used = {n for _, n in www_names()}
    assert [p for p in PUBLISH + SUBSCRIBE + SERVICES if not any(fnmatchcase(n, p) or fnmatchcase(n + "/set_parameters", p)
            or fnmatchcase(n + "/get_parameters", p) for n in used)] == []


def test_the_watchdog_topic_stays_allowed():
    assert "/web/heartbeat" in SUBSCRIBE                 # web_server_node.py, ws_probe.probe


def test_rosbridge_splits_publish_from_subscribe():          # 2.7.1 (Jazzy) and 4.2.1 (Lyrical)
    a = launch_arguments()
    assert set(a) == {"topics_pub_glob", "topics_sub_glob", "services_glob", "params_glob", "actions_glob"}
    assert "/scan" not in a["topics_pub_glob"] and "/pad/foot" in a["topics_pub_glob"]
    assert a["params_glob"] == "[/r2_web/no_params]"


def test_no_action_goals_from_the_browser():                  # "[]" would not stop advertise_action in 2.7.1
    assert launch_arguments()["actions_glob"] == "[/r2_web/no_actions]"
    ws, rosapi = node_parameters()
    assert ws["actions_glob"] == "[/r2_web/no_actions]" and "actions_glob" not in rosapi
    assert {k: v for k, v in ws.items() if k != "actions_glob"} == rosapi


def test_supported_versions():
    assert supported((2, 7, 1)) and supported((4, 2, 1)) and supported((2, 8, 0))
    assert not supported((2, 6, 0)) and not supported((3, 3, 1)) and not supported((4, 1, 0))


def test_nav2_names_only_with_the_nav2_capability(monkeypatch):
    monkeypatch.setitem(EXTENSIONS["nav2"], "subscribe", ("/plan",))
    monkeypatch.setitem(EXTENSIONS["map"], "subscribe", ("/map",))
    assert "/plan" not in launch_arguments()["topics_sub_glob"]
    assert "/plan" in launch_arguments(enabled=["nav2"])["topics_sub_glob"]
    assert "/map" in launch_arguments()["topics_sub_glob"]                    # light tier: the Pi 4 too


def test_glob_string_and_version():
    assert glob_string(["/b", "/a", "/a"]) == "[/a, /b]"
    assert version_of("<package><version>2.7.1</version></package>") == (2, 7, 1)


def test_the_launch_file_passes_them():                       # the XML launch does not pass actions_glob: plain Nodes
    src = (ROOT / "launch" / "web.launch.py").read_text(encoding="utf-8")
    assert "from r2_web.rosbridge_allow import" in src and "node_parameters(" in src and "supported(" in src
    assert 'executable="rosbridge_websocket"' in src and 'executable="rosapi_node"' in src
    assert "rosbridge_websocket_launch.xml" not in src and "value_type=str" in src
    assert "from r2_sensors.hardware import" in src
