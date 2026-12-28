# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""R2 live in Lichtblick (GET /lichtblick): only the app gets in, the bridge it starts accepts nothing, and
it lives only while somebody looks."""
import json
import re
import socket
import time

import pytest

from r2_web import lichtblick
from r2_web.ws_filter import PublishFilter

NAMES = {"10.42.0.1", "r2pi", "r2pi.local"}
APP = {"Upgrade": "websocket", "Connection": "Upgrade", "Origin": "file://", "Host": "10.42.0.1:8080"}


@pytest.mark.parametrize("change, code", [
    ({}, 0),
    ({"Host": "r2pi.local:8080"}, 0),
    ({"Upgrade": ""}, 400),
    ({"Connection": "keep-alive"}, 400),
    ({"Origin": "http://10.42.0.1:8080"}, 403),       # a web page, even the Pi's: it has /rosbridge
    ({"Origin": "https://evil.example"}, 403),
    ({"Origin": "null"}, 403),                        # a sandboxed iframe of any web page
    ({"Origin": None}, 403),
    ({"Host": "evil.example:8080"}, 403),             # someone's domain that points at the Pi
])
def test_only_the_app_gets_in(change, code):
    headers = {k: v for k, v in {**APP, **change}.items() if v is not None}
    assert lichtblick.allowed(headers, NAMES)[0] == code


def params(cmd):
    return dict(a.split(":=", 1) for a in cmd if ":=" in a and not a.startswith("__node"))


def test_the_bridge_accepts_nothing():
    p = params(lichtblick.command("/x/foxglove_bridge"))
    assert p["address"] == "127.0.0.1" and p["port"] == str(lichtblick.PORT)
    assert json.loads(p["capabilities"]) == ["connectionGraph"]        # no clientPublish, services nor parameters
    for k in ("client_topic_whitelist", "service_whitelist", "param_whitelist"):
        assert not any(re.search(rx, "/foot/cmd_vel") or re.search(rx, "") for rx in json.loads(p[k]))


def test_the_bridge_shows_the_navigation_and_nothing_else():
    rx, = json.loads(params(lichtblick.command("/x"))["topic_whitelist"])
    for t in ("/tf", "/tf_static", "/scan", "/odom", "/foot/cmd_vel", "/imu/data", "/range/tof_left", "/nav/state"):
        assert re.fullmatch(rx, t), t
    for t in ("/mega/log", "/cameras/front/image_raw/compressed", "/rosout", "/scan_raw", "/tfx"):
        assert not re.fullmatch(rx, t), t


def test_a_client_that_tries_to_publish_is_closed():
    body = json.dumps({"op": "advertise", "channels": [{"id": 1, "topic": "/foot/cmd_vel"}]}).encode()
    frame = bytes([0x81, 0x80 | len(body)]) + b"\0\0\0\0" + body
    assert PublishFilter(()).feed(frame) is None


def test_no_foxglove_bridge_installed(tmp_path):
    def missing(_name):
        raise LookupError
    assert lichtblick.bridge_binary(missing) is None
    assert lichtblick.bridge_binary(lambda _n: str(tmp_path)) is None
    live = lichtblick.LiveBridge(None)
    assert live.join()[0] == 503 and live.status() == {"available": False, "path": "/lichtblick", "clients": 0}


class FakeProc:
    """The bridge's process: listens (or not) while it is alive."""
    started = 0

    def __init__(self, _cmd, listens=True, **_kw):
        FakeProc.started += 1
        self.code, self.sock = None, None
        if listens:
            self.sock = socket.create_server(("127.0.0.1", FakeProc.port))
        else:
            self.code = 1

    def poll(self):
        return self.code

    def terminate(self):
        self.code = 0
        self.sock.close()

    kill = terminate

    def wait(self, _t=None):
        return self.code


@pytest.fixture
def port():
    s = socket.create_server(("127.0.0.1", 0))
    FakeProc.port, FakeProc.started = s.getsockname()[1], 0
    s.close()
    return FakeProc.port


def test_one_bridge_for_all_and_none_when_the_last_leaves(port):
    live = lichtblick.LiveBridge(["x"], port=port, grace=0.2, popen=FakeProc)
    assert live.join() == (0, "") and live.join() == (0, "")
    assert FakeProc.started == 1 and live.status()["clients"] == 2
    live.leave()
    time.sleep(0.4)
    assert live.proc is not None                      # one still looks
    live.leave()
    time.sleep(0.1)
    assert live.join() == (0, "") and FakeProc.started == 1     # back within the grace: the same one
    live.leave()
    time.sleep(0.5)
    assert live.proc is None
    assert live.join() == (0, "") and FakeProc.started == 2
    live.close()
    assert live.proc is None


def test_a_dead_bridge_is_started_again(port):
    live = lichtblick.LiveBridge(["x"], port=port, popen=FakeProc)
    live.join()
    live.proc.terminate()
    assert live.join() == (0, "") and FakeProc.started == 2
    live.close()


def test_no_more_than_the_limit(port):
    live = lichtblick.LiveBridge(["x"], port=port, popen=FakeProc)
    assert [live.join()[0] for _ in range(lichtblick.MAX_CLIENTS + 1)] == [0] * lichtblick.MAX_CLIENTS + [503]
    live.close()


def test_a_bridge_that_does_not_start_says_so(port):
    live = lichtblick.LiveBridge(["x"], port=port, start=0.5, popen=lambda c, **k: FakeProc(c, listens=False))
    assert live.join()[0] == 503 and live.clients == 0 and live.proc is None
