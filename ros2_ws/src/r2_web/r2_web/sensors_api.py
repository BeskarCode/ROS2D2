# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""/api/sensors for the web console's sensor setup: read and save sensors.yaml.
No ROS here, so it can be tested on its own."""

import os
import re
import statistics

from r2_sensors.config import SensorConfigError, parse_sensors
from r2_sensors.floor import computed_floor, is_floor


def sensors_payload(default, user, lidar_dev="/dev/r2-lidar"):
    """What the sensor setup page loads. A broken file comes back as `error`, never raises."""
    path = user if os.path.isfile(user) else default
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except OSError as e:
        return {"file": path, "saved": path == user, "yaml": "", "sensors": {},
                "error": f"{path}: {e.strerror}", "lidar_device": os.path.exists(lidar_dev)}
    try:
        sensors, error = parse_sensors(text), None
    except SensorConfigError as e:
        sensors, error = {}, str(e)
    return {"file": path, "saved": path == user, "yaml": text, "sensors": sensors,
            "error": error, "lidar_device": os.path.exists(lidar_dev)}


def save_sensors(text, user):
    """(HTTP code, body). Only a valid file is written; a bad one leaves the old file alone."""
    try:
        parse_sensors(text)
    except SensorConfigError as e:
        return 400, {"error": f"not saved: {e}"}
    os.makedirs(os.path.dirname(user), exist_ok=True)
    text = text if text.endswith("\n") else text + "\n"
    tmp = f"{user}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:     # whole file or nothing: the nodes re-read it any time
        f.write(text)
    os.replace(tmp, user)
    return 200, {"ok": True, "file": user, "yaml": text}


def _yaml_value(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, dict):
        return "{" + ", ".join(f"{k}: {_yaml_value(x)}" for k, x in v.items()) + "}"
    return str(v)


def set_fields(default, user, name, fields):
    """(HTTP code, body). Writes these fields of one sensor in the saved sensors.yaml (the package's
    when none was saved yet): replaces the lines they have, adds the ones it has not. Nothing else -
    comments, other sensors, or changes not saved in the console - is touched."""
    path = user if os.path.exists(user) else default
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
        sensors = parse_sensors(text)
    except (OSError, SensorConfigError) as e:
        return 400, {"error": f"not saved: {e}"}
    if name not in sensors:
        return 400, {"error": f"not saved: unknown sensor {name} in {path} (save the console first)"}
    lines = text.splitlines(keepends=True)
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += "\n"
    head = re.compile(rf"^{re.escape(name)}:\s*(#.*)?$")
    start = next((i for i, ln in enumerate(lines) if head.match(ln.rstrip("\r\n"))), None)
    if start is None:
        return 400, {"error": f"not changed: {name} is not written as a block in {path}; "
                              f"set {', '.join(fields)} in the File tab"}
    end = next((i for i in range(start + 1, len(lines)) if lines[i][:1] not in (" ", "\t", "\n", "\r", "#")), len(lines))
    after = next((i for i in range(start + 1, end) if lines[i].lstrip().startswith("type:")), start) + 1
    for key, v in fields.items():
        value = f"  {key}: {_yaml_value(v)}\n"
        at = next((i for i in range(start + 1, end) if lines[i].lstrip().startswith(f"{key}:")), None)
        if at is not None:
            lines[at] = value
        else:
            lines.insert(after, value)
            after, end = after + 1, end + 1
    return save_sensors("".join(lines), user)


def set_enabled(default, user, name, enabled):
    """(HTTP code, body). The console's in use / ignored switch: only that sensor's enabled line."""
    return set_fields(default, user, name, {"enabled": bool(enabled)})


# ---- a floor sensor's normal reading, and a look at a free one: readings are m, or None for no echo
MIN_READINGS = 10
# m: more than this and it is not looking at one still, flat floor. A VL53L0X's own noise (about 1.5 cm)
# already spreads 4 cm; the median of a few dozen readings is still good to a few mm
MAX_SPREAD = 0.05
MAX_OFF = 0.5             # of the computed floor: farther than this, the height or the angle is wrong


def calibration(readings, sensor, auto_on):
    """(HTTP code, body): what a floor sensor reads on this floor, or why it cannot be taken. The
    spread is the range of the middle 80 % of the readings (a wild one does not count)."""
    if auto_on:
        return 409, {"error": "not calibrated: switch the automatic mode off first"}
    seen = sorted(r for r in readings if r is not None)
    if len(seen) < MIN_READINGS:
        return 422, {"error": f"not calibrated: only {len(seen)} readings of the floor in 3 s (it needs {MIN_READINGS}): "
                              "is the sensor connected, and is there floor in front of it?"}
    cut = len(seen) // 10
    middle = seen[cut:len(seen) - cut]
    normal, spread = statistics.median(seen), middle[-1] - middle[0]
    if spread > MAX_SPREAD:
        return 422, {"error": f"not calibrated: the readings spread {spread * 100:.1f} cm (at most {MAX_SPREAD * 100:.0f}): "
                              "keep R2 still on a flat floor with nothing in front"}
    expected = computed_floor(sensor)
    if abs(normal - expected) > MAX_OFF * expected:
        return 422, {"error": f"not calibrated: it reads {normal:.2f} m and at its height and angle the floor is at about "
                              f"{expected:.2f} m: check z and pitch_deg"}
    return 200, {"floor_normal": round(normal, 3), "floor_spread": round(spread, 3), "count": len(seen)}


def free_check(readings, sensor):
    """Does a sensor that should see nothing see something (the floor, R2 itself)? Yes when at least
    half its readings do, nearer than the end of its range."""
    seen = [r for r in readings if r is not None]
    median = round(statistics.median(seen), 3) if seen else None
    sees = bool(seen) and 2 * len(seen) >= len(readings) and median < sensor["range_max"] - 0.05
    return {"sees": sees, "median": median, "count": len(readings)}


def sensor_for(default, user, name, floor=False):
    """(sensor, None) of the saved sensors.yaml, or (None, (400, body)) when it cannot be read or measured."""
    p = sensors_payload(default, user)
    s = p["sensors"].get(name)
    if p["error"]:
        return None, (400, {"error": f"not done: {p['error']}"})
    if s is None or s["type"] == "rplidar_c1":
        return None, (400, {"error": f"not done: {name} is not a distance sensor of the saved sensors.yaml (save the console first)"})
    if floor and not is_floor(s):
        return None, (400, {"error": f"not done: {name} is not a floor sensor: set its mode to floor and save first"})
    return s, None


def calibrate(default, user, name, read, autonomous):
    """POST /api/sensors/calibrate: read(name) gives its readings of 3 s, autonomous() whether a mode
    drives (asked before and after: it may start meanwhile). Saves the reading and where the sensor was."""
    s, bad = sensor_for(default, user, name, floor=True)
    if bad:
        return bad
    if autonomous():
        return calibration([], s, True)
    readings = read(name)
    code, body = calibration(readings, s, autonomous())
    if code != 200:
        return code, body
    fields = {"floor_normal": body["floor_normal"], "floor_spread": body["floor_spread"],
              "floor_at": {"z": s["z"], "pitch_deg": s["pitch_deg"]}}
    code, saved = set_fields(default, user, name, fields)
    return code, {**body, **fields, **saved} if code == 200 else saved


def check_free(default, user, name, read):
    """POST /api/sensors/check: what a sensor that should be free sees in 3 s."""
    s, bad = sensor_for(default, user, name)
    return bad or (200, free_check(read(name), s))
