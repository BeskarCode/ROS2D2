# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""R2 live in Lichtblick with one click from Live: ws://<pi>:8080/lichtblick, read only.

The first Lichtblick that connects starts a second foxglove_bridge, inside the Pi only (127.0.0.1), that
shows the navigation's topics and accepts nothing: no publishing, services or parameters. It stops GRACE_S
after the last one leaves, so the Pi works for it only while somebody looks. The pages' own bridge is not
touched. The web server relays the bytes (ws_relay.py), and its filter closes a client that tries to publish.

Who may connect: the Lichtblick app, whose page is a local file and says "Origin: file://" (no web page can
say that), asked for by one of the Pi's own names. Standard library only, no rclpy: it can be tested anywhere."""
import os
import socket
import subprocess
import threading
import time

from r2_web.http_body import _host_name
from r2_web.ws_relay import is_upgrade

PATH = "/lichtblick"
PORT = 8766
APP_ORIGIN = "file://"
MAX_CLIENTS = 3           # each one gets every topic: the Pi 4 and the WiFi are not for a crowd
GRACE_S = 10.0            # Lichtblick reconnects by itself after a WiFi cut: do not start it all again
START_S = 10.0
TOPICS = ("tf|tf_static|scan|odom|foot/cmd_vel|foot/loop|imu/data|imu/tilt|range/.*|nav/state|nav/plan|"
          "follow/state|come/state|wander/state|explore/state|r2/mode|r2/auto_mode")
NOTHING = '["(?!)"]'      # matches nothing


def allowed(headers, names):
    """(0, "") when it may go through; (400 or 403, why) if not."""
    if not is_upgrade(headers):
        return 400, "not a websocket upgrade"
    if headers.get("Origin") != APP_ORIGIN or _host_name(headers.get("Host", "")) not in names:
        return 403, "only the Lichtblick app"
    return 0, ""


def command(binary, port=PORT):
    params = {"port": port, "address": "127.0.0.1", "include_hidden": "false", "sysinfo": "false",
              "capabilities": '["connectionGraph"]', "topic_whitelist": f'["^/({TOPICS})$"]',
              "client_topic_whitelist": NOTHING, "service_whitelist": NOTHING, "param_whitelist": NOTHING}
    args = [a for k, v in params.items() for a in ("-p", f"{k}:={v}")]
    return ["nice", "-n", "10", binary, "--ros-args", "-r", "__node:=lichtblick_live", "--log-level", "warn", *args]


def bridge_binary(find_prefix):
    """foxglove_bridge's program, or None when it is not installed. find_prefix: ament's get_package_prefix."""
    try:
        path = os.path.join(find_prefix("foxglove_bridge"), "lib", "foxglove_bridge", "foxglove_bridge")
    except LookupError:            # PackageNotFoundError
        return None
    return path if os.path.exists(path) else None


class LiveBridge:
    """The read-only bridge's life: join() before a client is relayed, leave() when it goes."""

    def __init__(self, cmd, port=PORT, grace=GRACE_S, start=START_S, popen=subprocess.Popen):
        self.cmd, self.port, self.grace, self.start_s, self.popen = cmd, port, grace, start, popen
        self.lock = threading.Lock()
        self.proc, self.clients, self.timer = None, 0, None

    def status(self):
        return {"available": bool(self.cmd), "path": PATH, "clients": self.clients}

    def join(self):
        """(0, "") and the bridge listening, or (503, why). Every (0, "") needs its leave()."""
        if not self.cmd:
            return 503, "foxglove_bridge is not installed on this Pi"
        with self.lock:            # a second client waits here while the first one starts it
            if self.clients >= MAX_CLIENTS:
                return 503, f"{MAX_CLIENTS} Lichtblick are already connected"
            if self.timer:
                self.timer.cancel()
                self.timer = None
            if self.proc is None or self.proc.poll() is not None:
                self.proc = self.popen(self.cmd, stdin=subprocess.DEVNULL)
            if not self._listening():
                if not self.clients:
                    self._stop()
                return 503, "the bridge for Lichtblick did not start"
            self.clients += 1
            return 0, ""

    def leave(self):
        with self.lock:
            self.clients = max(0, self.clients - 1)
            if self.clients == 0 and self.timer is None:
                self.timer = threading.Timer(self.grace, self._idle)
                self.timer.daemon = True
                self.timer.start()

    def close(self):
        with self.lock:
            if self.timer:
                self.timer.cancel()
                self.timer = None
            self._stop()

    def _idle(self):
        with self.lock:
            self.timer = None
            if self.clients == 0:
                self._stop()

    def _listening(self):
        end = time.monotonic() + self.start_s
        while time.monotonic() < end and self.proc.poll() is None:
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=1).close()
                return True
            except OSError:
                time.sleep(0.1)
        return False

    def _stop(self):
        proc, self.proc = self.proc, None
        if proc is None or proc.poll() is not None:
            return
        proc.terminate()
        try:
            proc.wait(3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(3)
