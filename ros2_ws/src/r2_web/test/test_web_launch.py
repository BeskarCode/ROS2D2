# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""web_bridge:=foxglove|rosbridge: the launch starts one of the two bridges with the same allow list
(r2_web/rosbridge_allow.py, turned into foxglove_bridge's regex lists)."""
import re
from pathlib import Path

from r2_web.rosbridge_allow import (LATCHED, PUBLISH, SERVICES, SUBSCRIBE, foxglove_parameters,
                                    glob_to_regex)

SRC = Path(__file__).resolve().parent.parent.parent


def matches(name, regexes):
    return any(re.fullmatch(r, name) for r in regexes)


def example(pattern):
    return pattern.replace("*", "cam1")


def test_glob_to_regex():
    assert glob_to_regex("/cameras/*/faces") == "^/cameras/[^/]+/faces$"
    assert glob_to_regex("/r2/mode") == "^/r2/mode$"
    assert re.fullmatch(glob_to_regex("/a.b"), "/a.b") and not re.fullmatch(glob_to_regex("/a.b"), "/aXb")


def test_foxglove_lists_match_rosbridge_lists():
    p = foxglove_parameters()
    for name in SUBSCRIBE:
        assert matches(example(name), p["topic_whitelist"]), name
    for name in PUBLISH:
        if name not in LATCHED:
            assert matches(example(name), p["client_topic_whitelist"]), name
    for name in SERVICES:
        if name != "/rosapi/nodes":
            assert matches(example(name), p["service_whitelist"]), name
    for lst in ("topic_whitelist", "client_topic_whitelist", "service_whitelist"):
        assert not matches("/r2/anything_else", p[lst]), lst
        assert not matches("/cameras/cam1/faces/extra", p[lst]), lst


def test_foxglove_page_publishes_latched_through_web():
    p = foxglove_parameters()
    for topic in LATCHED:                       # POST /api/latched instead: web_console publishes them
        assert not matches(topic, p["client_topic_whitelist"]), topic
    assert not any("latched" in r for r in p["client_topic_whitelist"])


def test_foxglove_is_closed_and_local():
    p = foxglove_parameters()
    assert not matches("/rosapi/nodes", p["service_whitelist"])
    assert p["param_whitelist"] == ["(?!)"]
    assert p["capabilities"] == ["clientPublish", "services"]
    assert p["address"] == "127.0.0.1"
    assert p["sysinfo"] is False and p["include_hidden"] is False


def test_extensions_reach_foxglove_too():
    assert matches("/map", foxglove_parameters()["topic_whitelist"])          # "map" is always on
    assert matches("/map_nav/cmd", foxglove_parameters()["client_topic_whitelist"])


def test_web_bridge_arg():
    web = (SRC / "r2_web/launch/web.launch.py").read_text(encoding="utf-8")
    decl = 'DeclareLaunchArgument("web_bridge", default_value="foxglove", choices=["foxglove", "rosbridge"]'
    assert decl in web
    assert 'package="foxglove_bridge"' in web and "foxglove_parameters(" in web
    assert '"bridge": LaunchConfiguration("web_bridge")' in web
    bringup = (SRC / "r2_bringup/launch/dome_tracker.launch.py").read_text(encoding="utf-8")
    assert decl in bringup
    assert '"web_bridge": LaunchConfiguration("web_bridge")' in bringup
    service = SRC.parent.parent / "setup/r2d2.service"      # in the repo; a Pi only has ~/r2_ws/src
    if service.exists():
        assert 'R2D2_ARGS="web_bridge:=rosbridge"' in service.read_text(encoding="utf-8")
