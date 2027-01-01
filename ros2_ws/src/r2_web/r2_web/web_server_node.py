# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""R2 web console: serves the page that shows the cameras, their faces and a 3D R2
whose dome turns with /dome/speed_cmd, plus the camera setup page.

The pages talk to ROS through rosbridge, which only listens inside the Pi (127.0.0.1:9090): they
reach it through this server, GET /rosbridge (same origin, ws_relay.py). Otherwise this node only
serves files and a small HTTP API for what ROS topics cannot do:

  GET  /api/cameras   the USB cameras plugged in (stable path, name, sizes they offer),
                      the cameras in use and the cameras.yaml text in use
  POST /api/cameras   save cameras.yaml in ~/.config/ros2d2/ (body: {"yaml": "..."});
                      it then wins over the package's file. The file stays hand-editable.
  GET  /api/sensors   sensors.yaml in use: its text, the sensors, any error in it, and
                      whether the lidar is plugged in (/dev/r2-lidar)
  POST /api/sensors/enabled   {"name", "enabled"}: a sensor in use or ignored, only that line saved
  POST /api/sensors/calibrate   {"name"}: measures a floor sensor for 3 s on the flat floor and saves its
                      normal reading; refused (why in "error") with an automatic mode on, few or
                      moving readings, or a floor far from where it should be
  POST /api/sensors/check   {"name"}: what a free sensor sees in 3 s: {"sees", "median", "count"}
  POST /api/sensors   save sensors.yaml in ~/.config/ros2d2/ (body: {"yaml": "..."}), only if
                      it is valid; the sensors' poses follow at once (sensor_tf reloads it); a new
                      lidar scan mode or upside-down setting restarts only r2d2-lidar
                      ("lidar_restarted": true)
  GET  /api/nav       nav.yaml in use (the navigator's settings) and any error in it
  GET  /api/drive     the drive calibration: its tests, floors and what is being recorded; ?floor=<id> what
                      was kept there and the settings it would give
  POST /api/drive     {"do": "floor|delete|start|stop|keep|discard|apply|undo", ...} (drive_api.py)
  GET  /api/calibrated  the calibration R2 moves with, or null (drive_api.py)
  GET  /api/saved     the settings saved under a name, and what each would change
  POST /api/saved     {"do": "save|load|delete", ...} (drive_api.py)
  POST /api/nav       save nav.yaml in ~/.config/ros2d2/ (body: {"yaml": "..."}), only if valid
  GET  /api/modes     modes.yaml in use (combo of each mode, follow settings), any error in it,
                      and the combo names the page may offer
  POST /api/modes     save modes.yaml in ~/.config/ros2d2/ (body: {"yaml": "..."}), only if valid;
                      then publishes /r2/modes/reload so the Mega bridge sends the new bindings
  POST /api/modes/start  {"mode": "goto|forward|patrol|follow|free"}: PS + L2 starts that mode (it swaps
                      combos with the mode that had PS + L2), saved and sent to the Mega the same way
  GET  /api/remote    remote.yaml in use (the virtual Navs' stick limit, guest mode, the phone's
                      favourite actions) and any error in it (then the defaults, as the bridge uses)
  POST /api/remote    save it in ~/.config/ros2d2/ (body: {"yaml": "..."}), only if valid; then
                      publishes /r2/remote/reload so the Mega bridge uses the new limit
  POST /api/restart   restart ROS2D2 (systemd unit r2d2) so a new camera list is used
  GET  /api/pico_board   pico_board.yaml in use (the Pico board's display timeout, brightness,
                      LED mode) and any error in it
  POST /api/pico_board   save it in ~/.config/ros2d2/ (body: {"yaml": "..."}), only if valid; the
                      Pico bridge sees it and sends it to the Pico at once
  GET  /api/firmware the Pico firmware: toolchain installed, check/flash state and log, the Pico's
                      commit, main's on GitHub and how they compare
  POST /api/firmware/check | flash | retry   check GitHub / pull, build and flash / copy again
  GET  /api/system    the Pi's software version (~/r2_ws/VERSION); with ?telemetry=1 also its
                      SD, RAM, CPU, temperature and power/heat flags (System tab, on demand)
  GET  /api/wifi/link   the WiFi link of each device with the Pi and which one is the asking browser
                      (the bitrate: the Pi 4's AP gives no dBm); changes go to the log every 10 s
  GET  /api/wifi        R2's own WiFi: the channel its AP picked when it started and how busy each was
  POST /api/wifi/survey | move   look at the channels now (AP stays up) | restart the AP so it moves
                      to the quietest (r2-wifi-channel, setup/install_wifi_channel.sh)
  GET  /api/domecams    each network camera's own /status (temperature, load, WiFi, reboots...),
                      asked now (System tab telemetry)
  POST /api/domecam/ota?camera=<name>   body: an ESP32-P4 camera's r2_domecam_p4.bin (at most 8 MiB);
                      the Pi sends it to that camera's :80/ota and waits for it to come back with it
  GET  /api/domecam/ota  that update's state (System tab)
  GET/POST /api/system/mode   {"mode": "sim"|"real"}: whether ROS2D2 runs the real droid or the simulation,
                      and switch it (root script r2-mode, setup/install_power.sh: sets sim:=true in
                      R2D2_ARGS and restarts ROS2D2); refused while an automatic mode drives
  GET/POST /api/system/slam   {"slam": "off"|"mapping"|"localize", "map": name}: the map now (and the saved
                      maps), and turn it on or off (the running launch changes the map's nodes, no restart);
                      refused while an automatic mode drives
  GET  /api/runs      the automatic runs run_recorder saved (~/r2_runs/), newest first; /api/runs/<id>
                      its summary; /api/runs/<id>/bag its .mcap (download); POST /api/runs/<id>/keep
                      {"keep": bool} and /api/runs/<id>/delete; POST /api/runs/limits how many
                      are kept (runs_api.py)
  POST /api/system/clock   {"t": browser time, s}: sets the Pi's clock when it is a minute or more off
                      (root script r2-clock, setup/install_power.sh); not while an automatic mode drives
  POST /api/system/power   {"action": "poweroff"|"reboot"}: shut the Pi down or restart it (root script
                      r2-power, setup/install_power.sh); refused while an automatic mode drives
  GET  /api/lidar/usb   the lidar's USB: connected, disconnected (here, in software) or absent
  GET  /lichtblick     R2 live for the Lichtblick app, read only (lichtblick.py)
  GET  /api/lichtblick whether this Pi can, and how many are connected
  POST /api/lidar/usb   {"connected": bool}: unplug it in software (motor stopped first) or plug
                      it back (root script r2-lidar-usb, setup/install_lidar_usb.sh)

http://<pi>:8080/          console        http://<pi>:8080/setup.html   camera, sensor and mode setup
"""

import functools
import glob
import gzip
import json
import math
import os
import socket
import subprocess
import threading
import time
import urllib.parse
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import rclpy
import yaml
from ament_index_python.packages import get_package_prefix, get_package_share_directory
from rcl_interfaces.msg import ParameterDescriptor
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
from nav_msgs.msg import Odometry
from sensor_msgs.msg import Imu, LaserScan, Range
from std_msgs.msg import Bool, Empty, String
from std_srvs.srv import Empty as EmptySrv, SetBool

from r2_camera.config import USER_CONFIG, config_path, load_cameras, usb_cameras
from r2_camera.source import list_modes
from r2_sensors.config import USER_CONFIG as SENSORS_USER_CONFIG
from r2_nav.modes import USER_MODES
from r2_shadow_bridge.remote_cfg import USER_REMOTE
from r2_web.remote_api import remote_payload, save_remote
from r2_nav.drive_store import DriveCalibration, read_calibrated
from r2_nav.saved_settings import SavedSettings
from r2_nav.nav_core import USER_CONFIG as NAV_USER_CONFIG
from r2_web.modes_api import modes_payload, save_modes, set_start_mode
from r2_web.nav_api import nav_payload, save_nav
from r2_web.lidar_api import lidar_needs_restart
from r2_web.lidar_usb_api import set_usb, usb_state
from r2_web.mode_api import ModeJob, SlamJob, Switch
from r2_web.clock_api import ClockJob
from r2_web.runs_api import RunsApi, byte_range, runs_route
from r2_web.power_api import PowerJob
from r2_web.restart_api import RestartJob
from r2_web.cameras_api import ModesCache, save_cameras
from r2_web.domecam_api import domecams_payload
from r2_web.domecam_ota import MAX_FIRMWARE, DomecamOta, base_url
from r2_web.http_body import MAX_BODY, BadBody, body_length, origin_ok, own_names
from r2_web.http_cache import GzipCache, cache_control, etag, wants_gzip
from r2_web.ws_probe import probe, probe_foxglove
from r2_web.bridge_api import bridge_payload, latched_message, node_names
from r2_web.rosbridge_allow import EXTENSIONS, LATCHED, foxglove_parameters
from r2_web.ws_filter import PublishFilter
from r2_web.ws_relay import PATH as RELAY_PATH, relay, upgrade_ok, upstream_request
from r2_web import lichtblick
from r2_web.heartbeat import heartbeat_json
from r2_web import wifi_api
from r2_web.drive_api import drive_get, drive_post, saved_post
from r2_web.wifi_link import LinkLog, read_link
from r2_web.sensors_api import calibrate, check_free, save_sensors, sensors_payload, set_enabled
from r2_web.system_api import addresses, system_payload
from r2_web.firmware_api import FirmwareJob, autonomous_active
from r2_web.pico_board_api import pico_board_payload, save_pico_board
from r2_pico_bridge.board_settings import USER_CONFIG as BOARD_USER_CONFIG

def _enabled_extensions():
    """The allow list's extensions this Pi has (as web.launch.py works them out)."""
    try:
        from r2_sensors.hardware import capabilities, detect_profile
    except ImportError:
        return []
    caps = capabilities(detect_profile())
    return [k for k in EXTENSIONS if caps.get(k)]


STARTED = time.time()   # tells the setup page a restart has really happened


def camera_name(path):
    """What the camera calls itself (from sysfs), e.g. 'Innomaker-U20CAM-720P'."""
    dev = os.path.basename(os.path.realpath(path))
    try:
        with open(f"/sys/class/video4linux/{dev}/name", encoding="utf-8") as f:
            return f.read().split(":")[0].strip()
    except OSError:
        return dev


CAMERA_MODES = ModesCache(list_modes)     # v4l2-ctl once per plugged camera, not on every poll


def detected_cameras():
    out = []
    by_id = {os.path.realpath(p): p for p in glob.glob("/dev/v4l/by-id/*video-index0")}
    for path in usb_cameras():
        dev = os.path.realpath(path)
        out.append({
            "path": path,                    # stable by USB port
            "id": by_id.get(dev, ""),        # stable by camera model/serial
            "device": dev,
            "name": camera_name(path),
            "modes": CAMERA_MODES.get(dev, "MJPG"),
        })
    return out


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript"}
    # one connection for the ~30 files of a page instead of one each (every answer has a
    # Content-Length: _json, the files, the errors); an idle connection is closed after 30 s
    protocol_version = "HTTP/1.1"
    timeout = 30
    ws_port = 9090          # rosbridge or foxglove_bridge, inside the Pi: GET /rosbridge relays to it
    bridge = "rosbridge"    # which one (web_bridge:= of the launch): GET /api/bridge
    nodes = staticmethod(lambda: {"nodes": []})
    live = lichtblick.LiveBridge(None)   # GET /lichtblick: set by the node when foxglove_bridge is installed
    publish_allowed = ()    # with foxglove_bridge: the topics a page may publish (the relay checks them)
    publish_latched = None  # with foxglove_bridge: (topic, data) -> publish it TRANSIENT_LOCAL
    default_config = ""
    sensors_default = ""
    nav_default = ""
    modes_default = ""
    board_default = ""
    on_modes_saved = staticmethod(lambda: None)
    on_remote_saved = staticmethod(lambda: None)
    firmware = None             # FirmwareJob, set by the node
    domecam_ota = None          # DomecamOta, set by the node
    prev_stat = None            # the last /proc/stat sample, for the CPU %
    stat_lock = threading.Lock()
    gzip_cache = GzipCache()

    def log_message(self, fmt, *args):
        pass

    def end_headers(self):
        # /api/ never kept; everything else kept but asked again every time (304 with its ETag when
        # unchanged): see http_cache
        self.send_header("Cache-Control", cache_control(self.path))
        tag, self._etag = getattr(self, "_etag", None), None     # one request's (a connection serves several)
        if tag:
            self.send_header("ETag", tag)
            self.send_header("Vary", "Accept-Encoding")     # the static files: plain or gzip
        super().end_headers()

    def _static(self):
        """A file of the console: 304 when the browser already has this very one (ETag), else
        the file as SimpleHTTPRequestHandler serves it, with its ETag."""
        self._etag = None
        fs = self.translate_path(self.path)
        if os.path.isdir(fs):
            fs = os.path.join(fs, "index.html")
        try:
            st = os.stat(fs)
        except OSError:
            return super().do_GET()
        gz = wants_gzip(fs, self.headers.get("Accept-Encoding", ""))
        tag = etag(st, "gzip" if gz else "")
        self._etag = tag
        # the tag decides, not the date: a deploy can leave an older modification time
        del self.headers["If-Modified-Since"]
        if tag in [t.strip() for t in self.headers.get("If-None-Match", "").split(",")]:
            self.send_response(304)
            self.end_headers()
            return None
        if gz:
            try:
                body = self.gzip_cache.get(fs, st)
            except OSError:
                self._etag = etag(st)       # served plain: the plain tag
                return super().do_GET()
            self.send_response(200)
            self.send_header("Content-Type", self.guess_type(fs))
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return None
        return super().do_GET()

    def _send_bag(self, rid):
        """A run's .mcap as a download, whole or the part asked for (Range: Lichtblick opens it from
        here), in 64 KB pieces (a run can be tens of MB)."""
        code, path = Handler.runs.bag_path(rid)
        if code != 200:
            return self._json(code, path)
        try:
            size = os.path.getsize(path)
            f = open(path, "rb")
        except OSError as e:
            return self._json(404, {"error": str(e)})
        with f:
            part = byte_range(self.headers.get("Range"), size)
            if part is False:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return None
            first, last = part or (0, size - 1)
            self.send_response(206 if part else 200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Disposition", f'attachment; filename="{rid}.mcap"')
            self.send_header("Accept-Ranges", "bytes")
            if part:
                self.send_header("Content-Range", f"bytes {first}-{last}/{size}")
            left = last - first + 1
            self.send_header("Content-Length", str(left))
            self.end_headers()
            f.seek(first)
            try:
                while left > 0:
                    chunk = f.read(min(65536, left))
                    if not chunk:
                        self.close_connection = True      # shorter than promised
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
            except (BrokenPipeError, ConnectionResetError):
                self.close_connection = True              # Lichtblick asks, reads the size and hangs up
        return None

    def _json(self, code, obj):
        body = json.dumps(obj, separators=(",", ":")).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        if len(body) > 50000 and "gzip" in (self.headers.get("Accept-Encoding") or ""):    # a long run: a fifth of it over the WiFi
            self.send_header("X-Full-Length", str(len(body)))      # unpacked: for the page's progress bar
            self.send_header("Content-Encoding", "gzip")
            body = gzip.compress(body, 1)
        self.send_header("Content-Length", str(len(body)))
        if self.close_connection:                # the client is told, not left waiting on it
            self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def _domecam_ota(self, raw):
        """(code, body) for POST /api/domecam/ota?camera=<name>: start sending raw to that camera."""
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
        name = (query.get("camera") or [""])[0]
        if raw is None:                      # the body did not all arrive
            return 400, {"error": "the firmware did not arrive whole: try again"}
        try:
            cameras = load_cameras(config_path(self.default_config))
        except (OSError, yaml.YAMLError) as e:
            return 500, {"error": str(e)}
        base = base_url((cameras.get(name) or {}).get("source"))
        if not base:
            return 400, {"error": f"{name or '?'} is not a network camera in cameras.yaml"}
        res = self.domecam_ota.start(name, base, raw)
        why = {"busy": "already updating a camera", "blocked": "stop the automatic mode first"}
        return (200, {"ok": True}) if res == "ok" else (409, {"error": why.get(res, res)})

    def _rosbridge(self):
        """GET /rosbridge: the page's WebSocket, relayed to rosbridge inside the Pi (ws_relay.py)."""
        code, why = upgrade_ok(self.headers, own_names(a["ip"] for a in addresses()))
        if code:
            self.close_connection = True
            return self._json(code, {"error": why})
        # foxglove_bridge 3.6.0 does not apply its own list of what a page may publish: checked here
        check = PublishFilter(Handler.publish_allowed) if Handler.bridge == "foxglove" else None
        self._relay_to(Handler.ws_port, check, "rosbridge is not running")

    def _lichtblick(self):
        """GET /lichtblick: the Lichtblick app's WebSocket, relayed to its own read-only bridge."""
        code, why = lichtblick.allowed(self.headers, own_names(a["ip"] for a in addresses()))
        if not code:
            code, why = Handler.live.join()
        if code:
            self.close_connection = True
            return self._json(code, {"error": why})
        try:
            self._relay_to(Handler.live.port, PublishFilter(()), "the bridge for Lichtblick is not running")
        finally:
            Handler.live.leave()

    def _relay_to(self, port, check, down):
        """The WebSocket this request opens, copied both ways to the bridge on `port` inside the Pi."""
        self.close_connection = True
        try:
            up = socket.create_connection(("127.0.0.1", port), timeout=3)
        except OSError:
            return self._json(502, {"error": down})
        try:
            up.settimeout(None)
            up.sendall(upstream_request(self.headers, port))
            self.connection.setblocking(False)       # whatever the reader already took past the request
            try:
                extra = self.rfile.peek(65536) or b""
            except (BlockingIOError, OSError):
                extra = b""
            self.connection.settimeout(None)         # the 30 s timeout would cut a quiet socket
            if extra:
                first = self.rfile.read(len(extra))
                if check is not None:
                    first = check.feed(first)
                    if first is None:
                        return
                if first:
                    up.sendall(first)
            relay(self.connection, up, client_filter=check)
        except OSError:
            pass
        finally:
            up.close()

    def do_GET(self):
        if self.path.split("?")[0] == RELAY_PATH:
            return self._rosbridge()
        if self.path.split("?")[0] == lichtblick.PATH:
            return self._lichtblick()
        if self.path.split("?")[0] == "/api/lichtblick":
            return self._json(200, Handler.live.status())
        if self.path.split("?")[0] == "/api/bridge":
            return self._json(200, bridge_payload(Handler.bridge))
        if self.path.split("?")[0] == "/api/nodes":
            return self._json(200, Handler.nodes())
        if self.path.split("?")[0] == "/api/drive":
            return self._json(*drive_get(Handler.drive, self.path))
        if self.path.split("?")[0] == "/api/calibrated":
            return self._json(200, {"calibrated": read_calibrated()})
        if self.path.split("?")[0] == "/api/saved":
            return self._json(200, {"saved": Handler.saved.list(), "now": Handler.saved.now()})
        if self.path.split("?")[0] == "/api/nav":
            return self._json(200, nav_payload(self.nav_default, NAV_USER_CONFIG))
        if self.path.split("?")[0] == "/api/modes":
            return self._json(200, modes_payload(self.modes_default, USER_MODES))
        if self.path.split("?")[0] == "/api/remote":
            return self._json(200, remote_payload(USER_REMOTE))
        if self.path.split("?")[0] == "/api/sensors":
            return self._json(200, sensors_payload(self.sensors_default, SENSORS_USER_CONFIG))
        if self.path.split("?")[0] == "/api/pico_board":
            return self._json(200, pico_board_payload(self.board_default, BOARD_USER_CONFIG))
        if self.path.split("?")[0] == "/api/lidar/usb":
            return self._json(*usb_state())
        if self.path.split("?")[0] == "/api/wifi/link":
            # every open page, every 5 s: the header's WiFi pill (this browser's link to the Pi)
            return self._json(200, read_link(self.client_address[0]))
        if self.path.split("?")[0] == "/api/wifi":
            return self._json(*wifi_api.last_pick())
        if self.path.split("?")[0] == "/api/domecams":
            try:
                cameras = load_cameras(config_path(self.default_config))
            except (OSError, yaml.YAMLError) as e:
                return self._json(500, {"error": str(e)})
            return self._json(200, domecams_payload(cameras))
        if self.path.split("?")[0] == "/api/domecam/ota":
            return self._json(200, self.domecam_ota.status())
        if self.path.split("?")[0] == "/api/firmware":
            return self._json(200, self.firmware.status())
        if self.path.split("?")[0] == "/api/system/mode":
            return self._json(*self.mode.get())
        if self.path.split("?")[0] == "/api/system/slam":
            return self._json(*self.slam.get())
        if self.path.split("?")[0] == "/api/goals":
            return self._json(*Handler.runs.goals())
        runs = runs_route(self.path)
        if runs is not None:
            rid, action = runs
            if not rid:
                return self._json(*Handler.runs.list())
            if action == "bag":
                return self._send_bag(rid)
            if action:
                return self._json(405, {"error": "use POST"})
            return self._json(*Handler.runs.summary(rid))
        if self.path.split("?")[0] == "/api/ping":
            # every open page, every 4 s: alive, and the Pi's wall clock (each page works out from it
            # how old every stamped message is: telemetry held up on the way must not look current)
            return self._json(200, {"ok": True, "t": time.time()})
        if self.path.split("?")[0] == "/api/system":
            # only the CPU sample is shared: a slow read here must not hold the other pages back
            with Handler.stat_lock:
                prev = Handler.prev_stat
            body, stat = system_payload("telemetry=1" in self.path, prev)
            with Handler.stat_lock:
                Handler.prev_stat = stat
            return self._json(200, body)
        if self.path.split("?")[0] != "/api/cameras":
            return self._static()
        path = config_path(self.default_config)
        try:
            with open(path, encoding="utf-8") as f:
                text = f.read()
            cameras = load_cameras(path)
        except (OSError, yaml.YAMLError) as e:
            return self._json(500, {"error": str(e)})
        body = {"file": path, "saved": path == USER_CONFIG, "yaml": text, "cameras": cameras, "started": STARTED}
        if "detect=0" not in self.path:          # ?detect=0: the settings only, no look at the USB cameras
            body["detected"] = detected_cameras()
        self._json(200, body)

    def do_POST(self):
        route = self.path.split("?")[0]
        names = own_names(a["ip"] for a in addresses())        # the Pi's names (addresses: cached 5 s)
        if not origin_ok(self.headers, names):   # a page of another site, open on the same WiFi
            self.close_connection = True
            return self._json(403, {"error": "the console only takes orders from its own pages"})
        try:
            # every route: the whole body, at most 1 MiB; a dome camera's firmware up to 8 MiB
            n = body_length(self.headers, MAX_FIRMWARE if route == "/api/domecam/ota" else MAX_BODY)
            raw = self.rfile.read(n)
        except BadBody as e:
            self.close_connection = True         # what is left of it cannot be skipped
            return self._json(400, {"error": str(e)})
        if len(raw) < n:                         # the client went before sending it all
            self.close_connection = True
        if route == "/api/latched":
            if Handler.publish_latched is None:
                return self._json(409, {"error": "only with web_bridge:=foxglove"})
            try:
                body = json.loads(raw)
            except ValueError as e:
                return self._json(400, {"error": str(e)})
            code, answer, what = latched_message(body)
            if what:
                Handler.publish_latched(*what)
            return self._json(code, answer)
        if route == "/api/restart":
            # answers first (restarting stops this very server); refused while a mode drives
            return self._json(*Handler.restart.request())
        if route == "/api/drive":
            return self._json(*drive_post(Handler.drive, raw, Handler.autonomous))
        if route == "/api/saved":
            return self._json(*saved_post(Handler.saved, raw, Handler.autonomous))
        if route == "/api/nav":
            try:
                text = json.loads(raw)["yaml"]
            except (ValueError, KeyError, TypeError) as e:
                return self._json(400, {"error": f"not saved: {e}"})
            return self._json(*save_nav(text, NAV_USER_CONFIG))
        if route == "/api/modes/start":
            try:
                mode = json.loads(raw)["mode"]
            except (ValueError, KeyError, TypeError) as e:
                return self._json(400, {"error": f"not saved: {e}"})
            code, body = set_start_mode(self.modes_default, USER_MODES, mode)
            if code == 200:
                self.on_modes_saved()
            return self._json(code, body)
        if route == "/api/remote":
            try:
                text = json.loads(raw)["yaml"]
            except (ValueError, KeyError, TypeError) as e:
                return self._json(400, {"error": f"not saved: {e}"})
            code, body = save_remote(text, USER_REMOTE)
            if code == 200:
                self.on_remote_saved()
            return self._json(code, body)
        if route == "/api/modes":
            try:
                text = json.loads(raw)["yaml"]
            except (ValueError, KeyError, TypeError) as e:
                return self._json(400, {"error": f"not saved: {e}"})
            code, body = save_modes(text, USER_MODES)
            if code == 200:
                self.on_modes_saved()
            return self._json(code, body)
        if route in ("/api/firmware/check", "/api/firmware/flash", "/api/firmware/retry"):
            if route.endswith("check"):
                self.firmware.check()
                return self._json(200, self.firmware.status())
            res = self.firmware.flash() if route.endswith("flash") else self.firmware.retry()
            return self._json(200 if res == "ok" else 409, {"ok": True} if res == "ok" else {"error": res})
        if route == "/api/domecam/ota":
            return self._json(*self._domecam_ota(raw if len(raw) == n else None))
        if route in ("/api/wifi/survey", "/api/wifi/move"):
            return self._json(*(wifi_api.survey() if route.endswith("survey") else wifi_api.move()))
        if route == "/api/system/mode":
            try:
                mode = json.loads(raw)["mode"]
            except (ValueError, KeyError, TypeError) as e:
                return self._json(400, {"error": f"not done: {e}"})
            return self._json(*self.mode.request(mode))
        if route == "/api/system/slam":
            try:
                body = json.loads(raw)
                slam, name = body["slam"], body.get("map", "")
            except (ValueError, KeyError, TypeError, AttributeError) as e:
                return self._json(400, {"error": f"not done: {e}"})
            return self._json(*self.slam.request(slam, name))
        if route == "/api/runs/limits":
            try:
                body = json.loads(raw)
            except ValueError as e:
                return self._json(400, {"error": f"not saved: {e}"})
            return self._json(*Handler.runs.set_limits(body))
        runs = runs_route(route)
        if runs is not None and runs[1] in ("keep", "delete"):
            rid, action = runs
            if action == "delete":
                return self._json(*Handler.runs.delete(rid))
            try:
                on = json.loads(raw)["keep"]
            except (ValueError, KeyError, TypeError) as e:
                return self._json(400, {"error": f"not done: {e}"})
            if not isinstance(on, bool):
                return self._json(400, {"error": "keep must be true or false"})
            return self._json(*Handler.runs.keep(rid, on))
        if route == "/api/system/clock":
            try:
                t = json.loads(raw)["t"]
            except (ValueError, KeyError, TypeError) as e:
                return self._json(400, {"error": f"not done: {e}"})
            return self._json(*self.clock.request(t))
        if route == "/api/system/power":
            try:
                action = json.loads(raw)["action"]
            except (ValueError, KeyError, TypeError) as e:
                return self._json(400, {"error": f"not done: {e}"})
            return self._json(*self.power.request(action))
        if route == "/api/lidar/usb":
            try:
                connected = json.loads(raw)["connected"]
            except (ValueError, KeyError, TypeError) as e:
                return self._json(400, {"error": f"not done: {e}"})
            return self._json(*set_usb(connected, stop_motor=self.stop_lidar_motor))
        if route == "/api/pico_board":
            try:
                text = json.loads(raw)["yaml"]
            except (ValueError, KeyError, TypeError) as e:
                return self._json(400, {"error": f"not saved: {e}"})
            return self._json(*save_pico_board(text, BOARD_USER_CONFIG))
        if route == "/api/sensors/enabled":
            try:
                body = json.loads(raw)
                name, enabled = body["name"], body["enabled"]
                if not isinstance(name, str) or not isinstance(enabled, bool):
                    raise ValueError("name must be text and enabled true or false")
            except (ValueError, KeyError, TypeError) as e:
                return self._json(400, {"error": f"not saved: {e}"})
            return self._json(*set_enabled(self.sensors_default, SENSORS_USER_CONFIG, name, enabled))
        if route in ("/api/sensors/calibrate", "/api/sensors/check"):
            try:
                name = json.loads(raw)["name"]
                if not isinstance(name, str):
                    raise ValueError("name must be text")
            except (ValueError, KeyError, TypeError) as e:
                return self._json(400, {"error": f"not done: {e}"})
            if route.endswith("check"):
                return self._json(*check_free(self.sensors_default, SENSORS_USER_CONFIG, name, Handler.read_range))
            return self._json(*calibrate(self.sensors_default, SENSORS_USER_CONFIG, name, Handler.read_range,
                                         Handler.autonomous))
        if route == "/api/sensors":
            try:
                text = json.loads(raw)["yaml"]
            except (ValueError, KeyError, TypeError) as e:
                return self._json(400, {"error": f"not saved: {e}"})
            old = sensors_payload(self.sensors_default, SENSORS_USER_CONFIG).get("yaml", "")
            code, body = save_sensors(text, SENSORS_USER_CONFIG)
            if code == 200 and lidar_needs_restart(old, text):
                # the driver's own parameters changed: restart just the lidar, after answering
                threading.Thread(target=lambda: subprocess.run(
                    ["sudo", "-n", "systemctl", "restart", "r2d2-lidar"], check=False), daemon=True).start()
                body = {**body, "lidar_restarted": True}
            return self._json(code, body)
        if route != "/api/cameras":
            return self._json(404, {"error": "not found"})
        try:
            body = json.loads(raw)
        except ValueError as e:
            return self._json(400, {"error": f"not saved: {e}"})
        self._json(*save_cameras(body, USER_CONFIG))


class WebServerNode(Node):
    def __init__(self):
        super().__init__("web_console")
        p = self.declare_parameter
        p("port", 8080)
        p("root", os.path.join(get_package_share_directory("r2_web"), "www"),
          ParameterDescriptor(description="Folder with index.html"))
        port = self.get_parameter("port").value
        root = self.get_parameter("root").value

        Handler.default_config = os.path.join(get_package_share_directory("r2_camera"), "config", "cameras.yaml")
        Handler.sensors_default = os.path.join(get_package_share_directory("r2_sensors"), "config", "sensors.yaml")
        Handler.nav_default = os.path.join(get_package_share_directory("r2_nav"), "config", "nav.yaml")
        Handler.modes_default = os.path.join(get_package_share_directory("r2_nav"), "config", "modes.yaml")
        Handler.board_default = os.path.join(get_package_share_directory("r2_pico_bridge"), "config", "pico_board.yaml")
        self.pub_reload = self.create_publisher(Empty, "/r2/modes/reload", 10)
        Handler.on_modes_saved = staticmethod(lambda: self.pub_reload.publish(Empty()))
        self.pub_remote_reload = self.create_publisher(Empty, "/r2/remote/reload", 10)
        Handler.on_remote_saved = staticmethod(lambda: self.pub_remote_reload.publish(Empty()))
        # the Pico firmware (System tab): what it needs to know, from ROS
        self.seen = {}          # topic -> (dict, monotonic time)
        for topic in ("/pico/state", "/nav/state", "/follow/state", "/come/state"):
            self.create_subscription(String, topic, lambda m, t=topic: self._remember(t, m), 10)
        self.release_client = self.create_client(SetBool, "/pico/release")
        self.stop_motor_client = self.create_client(EmptySrv, "/stop_motor")
        Handler.stop_lidar_motor = staticmethod(self._stop_lidar_motor)
        Handler.power = PowerJob(autonomous=self._autonomous, stop_motor=self._stop_lidar_motor)
        Handler.clock = ClockJob(autonomous=self._autonomous)
        Handler.runs = RunsApi(default=os.path.join(get_package_share_directory("r2_nav"), "config", "recorder.yaml"))
        Handler.autonomous = staticmethod(self._autonomous)
        Handler.read_range = staticmethod(self._read_range)
        Handler.drive = DriveCalibration(self._nav_now, lambda text: save_nav(text, NAV_USER_CONFIG), self._listen_drive)
        Handler.saved = SavedSettings(lambda: self._nav_now()[0], lambda text: save_nav(text, NAV_USER_CONFIG))
        self.drive_subs = []
        switch = Switch()           # no change of map while ROS2D2 restarts into the other mode
        Handler.mode = ModeJob(autonomous=self._autonomous, switch=switch)
        Handler.slam = SlamJob(autonomous=self._autonomous, switch=switch)
        Handler.restart = RestartJob(autonomous=self._autonomous)
        # rosbridge watchdog: a heartbeat every second, and every 15 s a check that rosbridge
        # still passes it on (it can stay alive and silent after an rclpy race when a page closes)
        self.declare_parameter("ws_port", 9090)
        Handler.ws_port = self.get_parameter("ws_port").value
        self.declare_parameter("bridge", "rosbridge")
        self.bridge = bridge_payload(self.get_parameter("bridge").value)["bridge"]
        Handler.bridge = self.bridge
        Handler.publish_allowed = foxglove_parameters(_enabled_extensions())["client_topic_whitelist"]
        binary = lichtblick.bridge_binary(get_package_prefix)
        Handler.live = lichtblick.LiveBridge(lichtblick.command(binary) if binary else None)
        Handler.nodes = staticmethod(lambda: node_names(self.get_node_names_and_namespaces()))
        if self.bridge == "foxglove":
            self._latch_copies()
        self.pub_heartbeat = self.create_publisher(String, "/web/heartbeat", 1)
        # The heartbeat also says how long ago the last /scan came, for the status bar's lidar pill:
        # the pages subscribed to /scan just for that, and rosbridge deserialized all 10 scans a
        # second to send one every 2 s. Here it is a raw subscription: only the time is kept.
        self.scan_at = None
        self.create_subscription(LaserScan, "/scan", self._on_scan_raw, qos_profile_sensor_data, raw=True)
        self.create_timer(1.0, self._heartbeat)
        threading.Thread(target=self._watch_rosbridge, daemon=True).start()
        threading.Thread(target=self._watch_wifi, daemon=True).start()
        Handler.domecam_ota = DomecamOta(autonomous=self._autonomous)
        Handler.firmware = FirmwareJob(release=self._release, pico_state=lambda: self._latest("/pico/state", 3.0),
                                       autonomous=self._autonomous)
        handler = functools.partial(Handler, directory=root)
        self.httpd = ThreadingHTTPServer(("0.0.0.0", port), handler)
        self.httpd.daemon_threads = True
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.get_logger().info(f"Web console on http://<this machine>:{port}/ (serving {root})")

    def _on_scan_raw(self, _data):
        self.scan_at = time.monotonic()

    def _watch_wifi(self):
        """Every 10 s: a line in the log when a device joins or leaves R2's WiFi or its link changes a
        lot (journalctl -u r2d2 | grep WiFi), to follow a lost link afterwards."""
        log = LinkLog()
        while rclpy.ok():
            try:
                for line in log.update(read_link(None)["stations"]):
                    self.get_logger().info(line)
            except Exception as e:  # noqa: BLE001 - the log must never stop the web server
                self.get_logger().warning(f"WiFi log: {e}", throttle_duration_sec=600)
            time.sleep(10)

    def _heartbeat(self):
        self.pub_heartbeat.publish(String(data=heartbeat_json(time.time(), time.monotonic(), self.scan_at)))

    def _remember(self, topic, msg):
        try:
            self.seen[topic] = (json.loads(msg.data), time.monotonic())
        except ValueError:
            pass

    def _latest(self, topic, max_age):
        data, at = self.seen.get(topic, (None, 0.0))
        return data if time.monotonic() - at <= max_age else None

    def _read_range(self, name, seconds=3.0):
        """What /range/<name> gives in that time: metres, or None for each no echo. From an HTTP thread;
        the subscription is made and removed by the executor's own thread (doing it from another one
        while rclpy waits on it is the InvalidHandle race)."""
        got, sub, made = [], [], threading.Event()

        def on_range(m):
            got.append(m.range if math.isfinite(m.range) and m.min_range <= m.range <= m.max_range else None)

        def make():
            sub.append(self.create_subscription(Range, f"/range/{name}", on_range, qos_profile_sensor_data))
            made.set()

        self.executor.create_task(make)
        made.wait(2.0)
        time.sleep(seconds)
        self.executor.create_task(lambda: [self.destroy_subscription(s) for s in sub])
        return list(got)

    def _nav_now(self):
        nav = nav_payload(Handler.nav_default, NAV_USER_CONFIG)
        return nav["yaml"], nav["nav"]

    def _listen_drive(self, on):
        """What the drive calibration measures with, only heard while it records. Made and removed by the
        executor's own thread, as in _read_range."""
        feed = Handler.drive.feed

        def on_odom(m):
            p, q = m.pose.pose.position, m.pose.pose.orientation
            feed("pose", p.x, p.y, 2 * math.atan2(q.z, q.w))

        def change():
            while self.drive_subs:
                self.destroy_subscription(self.drive_subs.pop())
            if on:
                self.drive_subs += [
                    self.create_subscription(String, "/mega/log", lambda m: feed("mega_line", m.data), 50),
                    self.create_subscription(Odometry, "/odom_rf2o", on_odom, 10),
                    self.create_subscription(Imu, "/imu/data", lambda m: feed("turn_rate", m.angular_velocity.z), qos_profile_sensor_data)]

        self.executor.create_task(change)

    def _autonomous(self):
        now = time.monotonic()
        nav, nav_at = self.seen.get("/nav/state", (None, 0.0))
        follow, follow_at = self.seen.get("/follow/state", (None, 0.0))
        come, come_at = self.seen.get("/come/state", (None, 0.0))
        return autonomous_active(nav, now - nav_at, follow, now - follow_at, come, now - come_at)

    def _release(self, on):
        """Ask the Pico bridge for the Pico's port (True) or give it back (False). From an HTTP
        thread: the node spins in the main thread and answers the future."""
        if not self.release_client.wait_for_service(timeout_sec=3.0):
            return False
        fut = self.release_client.call_async(SetBool.Request(data=on))
        done = threading.Event()
        fut.add_done_callback(lambda _: done.set())
        return done.wait(5.0) and fut.result() is not None and fut.result().success

    def _latch_copies(self):
        """foxglove_bridge publishes what a page sends as VOLATILE (and lost the first message after
        an advertise): a page POSTs a latched value to /api/latched and it is published here with
        TRANSIENT_LOCAL, so a node that starts later still gets the last one (as rosbridge's latch)."""
        kinds = {"std_msgs/msg/Bool": Bool, "std_msgs/msg/String": String}
        keep = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.latch_pubs = {}
        for topic, type_name in LATCHED.items():
            cls = kinds[type_name]
            self.latch_pubs[topic] = (self.create_publisher(cls, topic, keep), cls)

        def publish(topic, data):
            pub, cls = self.latch_pubs[topic]
            pub.publish(cls(data=data))
        Handler.publish_latched = staticmethod(publish)

    def _watch_rosbridge(self):
        port = self.get_parameter("ws_port").value
        foxglove = self.bridge == "foxglove"
        name = "foxglove_bridge" if foxglove else "rosbridge"
        pattern = "^/opt/ros/[a-z]+/lib/foxglove_bridge/foxglove_bridge" if foxglove \
            else "^python3 .*rosbridge_server/rosbridge_websocket"
        time.sleep(30)            # let it start
        misses = 0
        while rclpy.ok():
            try:
                ok = probe_foxglove("/web/heartbeat", port=port, wait=3.0) if foxglove \
                    else probe("/web/heartbeat", "std_msgs/msg/String", port=port, wait=3.0)
            except ConnectionRefusedError:   # not listening (starting, or respawning): not a silent one
                ok, misses = True, 0
            except OSError:       # it took the connection but never answered (a timeout): frozen
                ok = False
            misses = 0 if ok else misses + 1
            if misses >= 2:
                self.get_logger().error(f"{name} passes no messages any more: restarting it")
                subprocess.run(["pkill", "-f", pattern], check=False)
                time.sleep(2)
                subprocess.run(["pkill", "-KILL", "-f", pattern], check=False)   # if it ignored it
                misses = 0
                time.sleep(20)    # launch respawns it
            # every 5 s; a miss is checked again at once, so a frozen one is back in ~10 s. It freezes
            # when a page leaves while rclpy is waiting on its subscription (InvalidHandle in spin).
            time.sleep(1 if misses else 5)

    def _stop_lidar_motor(self):
        """Stop the lidar's motor before its USB is unplugged (a C1 keeps the last order). From an
        HTTP thread; no driver running = nothing to stop."""
        if not self.stop_motor_client.wait_for_service(timeout_sec=1.0):
            return
        fut = self.stop_motor_client.call_async(EmptySrv.Request())
        done = threading.Event()
        fut.add_done_callback(lambda _: done.set())
        done.wait(3.0)
        time.sleep(0.5)   # let the stop command leave the serial port before it goes

    def destroy_node(self):
        self.httpd.shutdown()
        Handler.live.close()
        super().destroy_node()


def main():
    rclpy.init()
    node = WebServerNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
