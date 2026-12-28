# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""rosbridge only listens inside the Pi: the pages reach it through the web server (GET /rosbridge),
which lets through only the Pi's own pages (Origin) and then copies bytes both ways. Against a
pretend rosbridge that answers 101 and echoes every byte back, and the real Handler on a socket."""
import functools
import http.client
import socket
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from r2_web import ws_probe
from r2_web.web_server_node import Handler
from r2_web.ws_relay import upgrade_ok

ROOT = Path(__file__).resolve().parent.parent
UPGRADE = {"Upgrade": "websocket", "Connection": "Upgrade", "Sec-WebSocket-Key": "dGhlIHNhbXBsZSBub25jZQ==",
           "Sec-WebSocket-Version": "13"}


class FakeRosbridge:
    """Reads the request up to the blank line, answers 101, then echoes what it gets."""

    def __init__(self):
        self.sock = socket.create_server(("127.0.0.1", 0))
        self.sock.settimeout(0.2)
        self.port = self.sock.getsockname()[1]
        self.connections, self.first_request, self.running = 0, None, True
        self.thread = threading.Thread(target=self._accept, daemon=True)
        self.thread.start()

    def _accept(self):
        while self.running:
            try:
                c, _ = self.sock.accept()
            except (socket.timeout, OSError):
                continue
            self.connections += 1
            threading.Thread(target=self._serve, args=(c,), daemon=True).start()

    def _serve(self, c):
        c.settimeout(5)
        req = b""
        try:
            while b"\r\n\r\n" not in req:
                b = c.recv(4096)
                if not b:
                    return
                req += b
            if self.first_request is None:
                self.first_request = req
            c.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n\r\n")
            rest = req.split(b"\r\n\r\n", 1)[1]
            if rest:
                c.sendall(rest)
            while (b := c.recv(65536)):
                c.sendall(b)
        except OSError:
            pass
        finally:
            c.close()

    def stop(self):
        """Nothing listening any more: a connect is refused (not taken into the backlog first)."""
        self.running = False
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.thread.join()
        self.sock.close()


@pytest.fixture
def relay_server(tmp_path):
    fake = FakeRosbridge()
    old = getattr(Handler, "ws_port", None)
    Handler.ws_port = fake.port
    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(tmp_path)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    srv.fake, srv.host = fake, f"127.0.0.1:{srv.server_address[1]}"
    yield srv
    srv.shutdown()
    srv.server_close()
    fake.stop()
    Handler.ws_port = old


def raw_get(srv, path, headers):
    c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=5)
    c.request("GET", path, headers=headers)
    r = c.getresponse()
    body = r.read()
    c.close()
    return r.status, body


def open_upgrade(srv, origin):
    s = socket.create_connection(("127.0.0.1", srv.server_address[1]), timeout=5)
    head = {**UPGRADE, "Host": srv.host, "Origin": origin}
    s.sendall(("GET /rosbridge HTTP/1.1\r\n" + "".join(f"{k}: {v}\r\n" for k, v in head.items()) + "\r\n").encode())
    resp = b""
    while b"\r\n\r\n" not in resp:
        b = s.recv(1)
        if not b:
            break
        resp += b
    return resp.split(b"\r\n", 1)[0], s


def recv_exact(s, n):
    out = b""
    while len(out) < n:
        b = s.recv(n - len(out))
        if not b:
            break
        out += b
    return out


def test_a_foreign_origin_is_refused(relay_server):
    host = relay_server.host                                   # "127.0.0.1:<port>"
    assert upgrade_ok({**UPGRADE, "Host": host, "Origin": "http://evil.example"}, {"127.0.0.1"})[0] == 403
    assert upgrade_ok({**UPGRADE, "Host": host}, {"127.0.0.1"})[0] == 403            # no Origin: refused here
    assert upgrade_ok({"Host": host, "Origin": f"http://{host}"}, {"127.0.0.1"})[0] == 400
    assert upgrade_ok({**UPGRADE, "Host": host, "Origin": f"http://{host}"}, {"127.0.0.1"}) == (0, "")
    status, _ = raw_get(relay_server, "/rosbridge", {**UPGRADE, "Origin": "http://evil.example"})
    assert status == 403 and relay_server.fake.connections == 0                       # rosbridge never saw it


def test_the_relay_passes_frames_both_ways(relay_server):
    status, s = open_upgrade(relay_server, origin=f"http://{relay_server.host}")
    assert status.startswith(b"HTTP/1.1 101")
    sent = ws_probe.frame('{"op":"subscribe","topic":"/web/heartbeat"}')
    s.sendall(sent)
    assert recv_exact(s, len(sent)) == sent                    # the fake echoes the bytes as they are
    s.close()
    assert relay_server.fake.first_request.startswith(b"GET / HTTP/1.1\r\n")
    assert b"Host: 127.0.0.1:" in relay_server.fake.first_request


def test_no_rosbridge_is_a_502(relay_server):
    relay_server.fake.stop()
    assert raw_get(relay_server, "/rosbridge", {**UPGRADE, "Origin": f"http://{relay_server.host}"})[0] == 502


def test_a_reconnect_gets_a_new_relay(relay_server):
    for _ in range(2):                                         # the page's 2 s retry after a drop
        status, s = open_upgrade(relay_server, origin=f"http://{relay_server.host}")
        assert status.startswith(b"HTTP/1.1 101")
        s.close()
    assert relay_server.fake.connections == 2


def test_rosbridge_only_listens_inside_the_pi():
    src = (ROOT / "launch" / "web.launch.py").read_text(encoding="utf-8")
    assert '"address": "127.0.0.1"' in src and '"address": ""' not in src


def test_lichtblick_gets_its_own_read_only_relay(relay_server, monkeypatch):
    calls = []

    class Live:
        port = relay_server.fake.port
        join = staticmethod(lambda: calls.append("join") or (0, ""))
        leave = staticmethod(lambda: calls.append("leave"))
    monkeypatch.setattr(Handler, "live", Live)
    page = {**UPGRADE, "Origin": f"http://{relay_server.host}"}
    assert raw_get(relay_server, "/lichtblick", page)[0] == 403 and calls == []      # a web page: refused, nothing started
    s = socket.create_connection(("127.0.0.1", relay_server.server_address[1]), timeout=5)
    head = {**UPGRADE, "Host": relay_server.host, "Origin": "file://"}
    s.sendall(("GET /lichtblick HTTP/1.1\r\n" + "".join(f"{k}: {v}\r\n" for k, v in head.items()) + "\r\n").encode())
    resp = b""
    while b"\r\n\r\n" not in resp:
        resp += s.recv(1)
    assert resp.startswith(b"HTTP/1.1 101") and calls == ["join"]
    sent = ws_probe.frame('{"op":"subscribe","subscriptions":[]}')
    s.sendall(sent)
    assert recv_exact(s, len(sent)) == sent
    s.sendall(ws_probe.frame('{"op":"advertise","channels":[{"id":1,"topic":"/foot/cmd_vel"}]}'))
    assert recv_exact(s, 1) == b""                                                   # publishing closes it
    s.close()
    for _ in range(50):
        if calls == ["join", "leave"]:
            break
        threading.Event().wait(0.1)
    assert calls == ["join", "leave"]
