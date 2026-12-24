# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The ROS-free decisions of the colour marker node (kept apart so they can be tested)."""

import json
import math

from r2_vision.color_marker import (bearing, color_warning, find_marker, match_fraction,
                                    model_from_pixel)


def wants_video(mode, preview, color_on_camera=False):
    """The camera only sends video while someone needs it (it is on_demand). When the camera
    finds the colour itself, following needs no video: only the console preview does."""
    return (mode == "follow" and not color_on_camera) or bool(preview)


PREVIEW_TTL_S = 3.0   # s: Setup -> Modes asks again every second; a page gone without its false lets go


def preview_live(asked_at, now, ttl=PREVIEW_TTL_S):
    """The console's colour preview is on: a /marker/preview true came less than ttl ago. A page
    that went away without sending false (a closed tab, a locked phone) must not keep the camera
    and the colour finder working for nobody."""
    return asked_at is not None and now - asked_at <= ttl


def detect_value(old_mode, new_mode, detect_on_camera):
    """What to tell a dome camera that searches itself when the mode changes: 2 (look for the
    colour) on entering follow, 1 (back to faces) on leaving it, None for nothing (other camera
    kinds, or no change). See colour_on_camera_result for cameras that cannot find a colour."""
    if not detect_on_camera or (old_mode == "follow") == (new_mode == "follow"):
        return None
    return 2 if new_mode == "follow" else 1


def frontal_pct(tol):
    """modes.yaml come.frontal_tol (0.05-0.5) -> the camera's frontal_tol, a whole % from 5 to 50."""
    return min(max(int(round(100 * float(tol))), 5), 50)


def camera_jobs(old_mode, new_mode, follow_cam, follow_on_camera, come_cam, come_on_camera, frontal_tol,
                gestures_cam=None, gestures_on_camera=False):
    """The dome camera commands of a mode change, in the order to queue them (CameraCommander):
    ("leave", cam) on leaving gestures (first, so the next mode's search is the last word), then
    ("follow", cam) / ("leave", cam) as detect_value says for the follow camera, then
    ("come", cam, frontal %) on entering come with a camera that searches itself (faces, detect=1),
    and ("gestures", cam) on entering gestures (detect=3).
    *_on_camera: that camera searches itself (detect: camera in cameras.yaml)."""
    jobs = []
    entering_g = new_mode == "gestures" and old_mode != "gestures"
    leaving_g = old_mode == "gestures" and new_mode != "gestures"
    if gestures_on_camera and leaving_g:
        jobs.append(("leave", gestures_cam))
    v = detect_value(old_mode, new_mode, follow_on_camera)
    if v is not None:
        jobs.append(("follow" if v == 2 else "leave", follow_cam))
    if come_on_camera and new_mode == "come" and old_mode != "come":
        jobs.append(("come", come_cam, frontal_pct(frontal_tol)))
    if gestures_on_camera and entering_g:
        jobs.append(("gestures", gestures_cam))
    return jobs


GESTURES_RETRY_S = 3.0   # s without a hands message in gestures: the camera is not searching them


def gestures_retry(mode, on_camera, last_hands, now, since, idle, timeout=GESTURES_RETRY_S):
    """Ask the camera for gestures (detect=3) again? In gestures, with a camera that searches itself,
    when its hands have not arrived for `timeout` s (it rebooted into faces, or the request was lost)
    and the last ask (`since`) was at least that long ago, with no command still going out."""
    if mode != "gestures" or not on_camera or not idle:
        return False
    last = since if last_hands is None else max(last_hands, since)
    return now - last >= timeout


def color_controls(model):
    """The camera's /control variables for a ColorModel, in the order to send them."""
    # whole numbers: modes.yaml may hold 12.0, and the camera only takes integers
    return [("color_h", int(model.h)), ("color_s", int(model.s)), ("color_v", int(model.v)),
            ("color_htol", int(round(model.hue_tol))), ("color_ltol", int(round(model.light_tol)))]


def colour_on_camera_result(responses):
    """responses: whether each color_controls variable was accepted. -> (the camera finds the
    colour itself, detect value to send). An ESP32-S3 camera does not know color_h: then the Pi
    follows the colour in its video as before, and the camera only pauses its faces (0)."""
    ok = bool(responses) and all(responses)
    return (True, 2) if ok else (False, 0)


def parse_pick(text):
    """/marker/pick JSON -> (x, y, hue_tol, light_tol) with x, y clamped to 0-1, or None."""
    try:
        d = json.loads(text)
        x, y = float(d["x"]), float(d["y"])
        hue_tol, light_tol = int(d["hue_tol"]), int(d["light_tol"])
    except (ValueError, KeyError, TypeError, OverflowError):
        return None
    if not (math.isfinite(x) and math.isfinite(y)):
        return None
    return (min(max(x, 0.0), 1.0), min(max(y, 0.0), 1.0),
            min(max(hue_tol, 2), 40), min(max(light_tol, 10), 120))   # modes.yaml ranges


def pick_result(bgr, x, y, hue_tol, light_tol):
    """Colour under the fractions (x, y) of the picture, as the console shows it."""
    hh, ww = bgr.shape[:2]
    px, py = min(int(x * ww), ww - 1), min(int(y * hh), hh - 1)
    m = model_from_pixel(bgr, px, py, hue_tol, light_tol)
    found = find_marker(bgr, m, None)
    r, g, b = (int(c) for c in bgr[py, px][::-1])
    return {"h": m.h, "s": m.s, "v": m.v, "rgb": [r, g, b], "warning": color_warning(m),
            "match": match_fraction(bgr, m), "area": found.area if found else 0.0}


def marker_json(marker, hfov_deg, t):
    if marker is None:
        return json.dumps({"seen": False, "bearing": 0.0, "area": 0.0, "cx": 0.0, "cy": 0.0, "t": t})
    return json.dumps({"seen": True, "bearing": bearing(marker, hfov_deg), "area": marker.area,
                       "cx": marker.cx, "cy": marker.cy, "t": t})
