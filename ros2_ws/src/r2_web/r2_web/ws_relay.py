# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The pages reach rosbridge through the web server: GET /rosbridge on :8080, same origin.
rosbridge itself only listens inside the Pi (127.0.0.1:9090) and never looks at where a page comes
from, so this is the one place that does. Only the HTTP Upgrade request is read; after it, bytes
are copied both ways as they are (rosbridge does the handshake, the masking and the frames).
Standard library only, no rclpy, so it can be tested anywhere."""
import socket
import threading

from r2_web.http_body import origin_ok

PATH = "/rosbridge"


def is_upgrade(headers):
    connection = [t.strip().lower() for t in (headers.get("Connection") or "").split(",")]
    return (headers.get("Upgrade") or "").lower() == "websocket" and "upgrade" in connection


def upgrade_ok(headers, names):
    """(0, "") when it may go through; (400, why) if it is not a WebSocket upgrade; (403, why) if
    the page is not one of the Pi's own (here Origin is required, unlike the POSTs)."""
    if not is_upgrade(headers):
        return 400, "not a websocket upgrade"
    if not headers.get("Origin") or not origin_ok(headers, names):
        return 403, "origin not allowed"
    return 0, ""


def upstream_request(headers, port):
    """The browser's request as rosbridge gets it: GET /, every header in its order, Host its own."""
    lines = ["GET / HTTP/1.1"]
    for k, v in headers.items():
        lines.append(f"Host: 127.0.0.1:{port}" if k.lower() == "host" else f"{k}: {v}")
    if not any(k.lower() == "host" for k in headers.keys()):
        lines.insert(1, f"Host: 127.0.0.1:{port}")
    return ("\r\n".join(lines) + "\r\n\r\n").encode("latin-1")


def _close_both(a, b):
    for s in (a, b):
        try:
            s.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass


def relay(a, b, bufsize=65536, client_filter=None):
    """Copy b -> a in a thread and a -> b here; when either side closes or fails, both are shut.
    With client_filter (ws_filter.PublishFilter), what the page (a) sends goes through it first and
    a None from it closes both."""
    def pump(src, dst, check=None):
        try:
            while (data := src.recv(bufsize)):
                if check is not None:
                    data = check.feed(data)
                    if data is None:
                        break
                if data:
                    dst.sendall(data)
        except OSError:
            pass
        finally:
            _close_both(src, dst)

    t = threading.Thread(target=pump, args=(b, a), daemon=True)
    t.start()
    pump(a, b, client_filter)
    t.join()
