# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Setup -> System: new firmware for an ESP32-P4 dome camera over the droid's WiFi. The browser
sends the build's r2_domecam_p4.bin to the Pi (POST /api/domecam/ota?camera=cam1), the Pi posts
it to the camera's :80/ota (firmware/r2_domecam_p4/main/ota.h) and waits until the camera is
back running it from its other partition, confirmed. The browser cannot reach the camera itself:
it lives on the droid's own WiFi.

The camera and the clock come in as functions, so this is tested without any of them."""

import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

MAX_FIRMWARE = 8 * 1024 * 1024      # one app partition of the camera (partitions.csv)
P4_CHIP_ID = 18                     # esp_chip_id_t ESP_CHIP_ID_ESP32P4, in the image header
STEPS = {"checking": "Asking the camera what it runs", "sending": "Sending the firmware to the camera",
         "restarting": "The camera restarts into it and gets back onto the WiFi",
         "done": "Updated", "failed": "Failed"}
BUSY = ("starting", "checking", "sending", "restarting")


def check_image(data):
    """None when data looks like an ESP32-P4 app image, else why not."""
    if not data:
        return "the file is empty"
    if len(data) > MAX_FIRMWARE:
        return f"the file is too big ({len(data)} bytes, at most {MAX_FIRMWARE})"
    if len(data) < 24 or data[0] != 0xE9:
        return "this is not an ESP32 firmware (pick build/r2_domecam_p4.bin)"
    chip = int.from_bytes(data[12:14], "little")
    if chip != P4_CHIP_ID:
        return f"this firmware is not for an ESP32-P4 (chip id {chip})"
    return None


def base_url(source):
    """http://cam:81/stream -> http://cam (its port 80), or None for a camera not on the network."""
    if not isinstance(source, str) or not source.startswith(("http://", "https://")):
        return None
    u = urllib.parse.urlsplit(source)
    return f"{u.scheme}://{u.hostname}" if u.hostname else None


def fetch_json(url, timeout=3.0):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read(8192).decode("utf-8", "replace"))


def post_firmware(url, data, timeout=180.0):
    """(HTTP code, text of the answer)."""
    req = urllib.request.Request(url, data=data, method="POST", headers={"Content-Type": "application/octet-stream"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(512).decode("utf-8", "replace").strip()
    except urllib.error.HTTPError as e:
        return e.code, e.read(512).decode("utf-8", "replace").strip()


def _version(s):
    return {"app": s.get("app"), "built": s.get("built")}


class DomecamOta:
    """One camera update at a time, in its own thread; status() is what the page shows."""

    def __init__(self, fetch=fetch_json, post=post_firmware, autonomous=lambda: False, sleep=time.sleep,
                 clock=time.monotonic, wait_s=90.0):
        self.fetch, self.post, self.autonomous, self.sleep, self.clock = fetch, post, autonomous, sleep, clock
        self.wait_s = wait_s
        self.lock = threading.Lock()
        self.thread = None
        self.state, self.error, self.camera = "idle", None, None
        self.before = self.after = None
        self.size = 0

    def status(self):
        return {"state": self.state, "step_text": STEPS.get(self.state, ""), "error": self.error,
                "camera": self.camera, "size": self.size, "before": self.before, "after": self.after}

    def start(self, camera, base, data):
        """"ok", "busy", "blocked" (an automatic mode drives), or why the file will not do."""
        bad = check_image(data)
        if bad:
            return bad
        with self.lock:
            if self.state in BUSY:
                return "busy"
            if self.autonomous():
                return "blocked"
            self.state, self.error, self.camera, self.size = "starting", None, camera, len(data)
            self.before = self.after = None
            self.thread = threading.Thread(target=self._run, args=(base, data), daemon=True)
            self.thread.start()
            return "ok"

    def wait(self, timeout=None):
        if self.thread:
            self.thread.join(timeout)

    def _run(self, base, data):
        try:
            self.state = "checking"
            try:
                now = self.fetch(f"{base}/status")
            except Exception as e:      # off, out of range
                raise RuntimeError(f"the camera does not answer ({getattr(e, 'reason', e)})") from None
            if now.get("board") != "esp32p4":
                raise RuntimeError(f"this camera is not an ESP32-P4 ({now.get('board') or '?'})")
            if "app" not in now:
                raise RuntimeError("this camera's firmware cannot be updated over the WiFi yet: "
                                   "flash it by USB once (firmware/r2_domecam_p4/README.md)")
            self.before = _version(now)
            self.state = "sending"
            try:
                code, text = self.post(f"{base}/ota", data)
            except Exception as e:
                raise RuntimeError(f"the upload stopped ({getattr(e, 'reason', e)})") from None
            if code != 200:
                raise RuntimeError(f"the camera refused it: {text or code}")
            self.state = "restarting"
            end = self.clock() + self.wait_s
            while self.clock() < end:
                self.sleep(2.0)
                try:
                    s = self.fetch(f"{base}/status")
                except Exception:
                    continue            # still restarting
                if s.get("app") and s.get("app") != self.before["app"] and s.get("app_pending") == 0:
                    self.after = _version(s)
                    self.state = "done"
                    return
            raise RuntimeError(f"the camera did not come back confirmed in {self.wait_s:.0f} s; if the new "
                               "firmware does not get onto the WiFi it goes back to the one before by itself")
        except Exception as e:          # anything: the job must end, never stay busy
            self.state, self.error = "failed", str(e)
