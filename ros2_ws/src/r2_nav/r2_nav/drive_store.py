# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The drive calibration's recordings, one set per floor (Garden, Home, Event...), and its settings put
to use or taken back. No ROS here.

  ~/.config/ros2d2/drive/<floor>.json   the name and, for each test, what was measured and its samples
                                        (kept so that a better sum can be done again without driving)
  ~/.config/ros2d2/drive/undo.json      what the settings were before the last Apply
  ~/.config/ros2d2/drive.yaml           the Mega bridge's values (NAV below go to nav.yaml instead)
  ~/.config/ros2d2/calibrated.json      {"name", "at"}: the calibration this droid moves with. Without it the
                                        Mega bridge starts no automatic mode

A recording waits for the driver's yes: stop() measures it, keep() saves it over the older one, discard()
leaves the older one as it was."""
import json
import os
import re
import tempfile
import threading
import time

import numpy as np
import yaml

from r2_nav.drive_calib import BY_ID, LIMITS, TESTS, Track, TrackBuilder, checks, live, measure, settings

ROOT = os.path.expanduser("~/.config/ros2d2")
DRIVE_FILE = os.path.join(ROOT, "drive.yaml")
CALIBRATED = "calibrated.json"
# which file each value goes to. The other measured ones are only shown.
NAV = ("max_speed", "accel", "decel", "max_turn_deg", "turn_accel_deg")
BRIDGE = {"drive_units_per_mps": 50.0, "turn_units_per_radps": 30.0,    # with the bridge's own values: measured on
          "auto_start": 0.0, "auto_turn_start": 14.0,                  # the first droid
          "auto_turn_gentle": 24.0, "auto_creep_units": 8.0}
MAX_S = 60.0          # s a recording may last: a forgotten one ends by itself
MAX_FLOORS = 20


class DriveError(Exception):
    """Said to the driver as it is."""


def slug(name):
    s = re.sub(r"[^a-z0-9]+", "-", str(name).lower()).strip("-")[:40]
    if not s or s == "undo":
        raise DriveError("it needs a name, with letters or numbers")
    return s


def write(path, text):
    """In one go: a power cut never leaves half a file."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".drive-", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


def set_values(text, values):
    """A yaml's text with those top-level values changed, comments and all the rest as they were.
    None takes the line out (the default counts again)."""
    lines = text.splitlines()
    for key, value in values.items():
        rx = re.compile(rf"^{re.escape(key)}:\s*[^\s#]*(\s*#.*)?$")
        at = next((i for i, x in enumerate(lines) if rx.match(x)), None)
        if value is None:
            if at is not None:
                del lines[at]
        elif at is None:
            lines.append(f"{key}: {value}")
        else:
            lines[at] = f"{key}: {value}{rx.match(lines[at])[1] or ''}"
    return "\n".join(lines) + "\n"


def read_calibrated(root=ROOT):
    """{"name", "at"} of the calibration in use, or None: this droid was never calibrated (or the file is broken)."""
    try:
        with open(os.path.join(root, CALIBRATED), encoding="utf-8") as f:
            return as_calibrated(json.load(f))
    except (OSError, ValueError):
        return None


def as_calibrated(d):
    ok = isinstance(d, dict) and isinstance(d.get("name"), str) and d["name"].strip()
    at = d.get("at") if ok else None
    return {"name": " ".join(d["name"].split())[:40], "at": at if isinstance(at, (int, float)) else 0} if ok else None


def write_calibrated(root, c):
    path = os.path.join(root, CALIBRATED)
    if c:
        write(path, json.dumps(c))
    elif os.path.exists(path):
        os.remove(path)


def fits(k, v):
    """Inside LIMITS, or the bridge's own value (a start from 0 is the usual one)."""
    return isinstance(v, (int, float)) and not isinstance(v, bool) and (LIMITS[k][0] <= v <= LIMITS[k][1] or v == BRIDGE.get(k))


def good_drive(d):
    """Only the known names, with values that fit."""
    return {k: v for k, v in d.items() if k in BRIDGE and fits(k, v)} if isinstance(d, dict) else {}


def read_drive(path):
    """drive.yaml -> {name: value}, only known names inside LIMITS; {} without it or broken."""
    try:
        with open(path, encoding="utf-8") as f:
            return good_drive(yaml.safe_load(f))
    except (OSError, yaml.YAMLError):
        return {}


class DriveCalibration:
    """nav: () -> (nav.yaml's text, its values, defaults and all); save_nav: text -> (code, body).
    listen(on): the topics are only heard while recording."""

    def __init__(self, nav, save_nav, listen=lambda on: None, root=ROOT, clock=time.monotonic):
        self.nav, self.save_nav, self.listen, self.clock = nav, save_nav, listen, clock
        self.root, self.dir, self.drive_file = root, os.path.join(root, "drive"), os.path.join(root, "drive.yaml")
        self.lock = threading.RLock()
        self.rec = None            # {"floor", "test", "at", "builder"} while recording
        self.waiting = None        # {"floor", "test", "track", "result"}: for the driver to keep or not

    # ---- what the topics bring (only while recording)
    def feed(self, what, *args):
        with self.lock:
            if self.rec:
                if self.clock() - self.rec["at"] > MAX_S:
                    self._stop()
                else:
                    getattr(self.rec["builder"], what)(self.clock(), *args)

    # ---- the floors
    def _path(self, floor):
        return os.path.join(self.dir, slug(floor) + ".json")

    def _load(self, floor):
        try:
            with open(self._path(floor), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            raise DriveError(f"no floor called {floor}") from None

    def floors(self):
        out = []
        for f in sorted(os.listdir(self.dir)) if os.path.isdir(self.dir) else []:
            if f.endswith(".json") and f != "undo.json":
                try:
                    d = self._load(f[:-5])
                    out.append({"id": f[:-5], "name": d["name"], "tests": len(d["tests"])})
                except (DriveError, KeyError, TypeError):
                    continue
        return out

    def add_floor(self, name):
        with self.lock:
            name = " ".join(str(name).split())[:40]
            if os.path.exists(self._path(name)):
                raise DriveError("there is a floor with that name already")
            if len(self.floors()) >= MAX_FLOORS:
                raise DriveError(f"{MAX_FLOORS} floors at most: delete one")
            write(self._path(name), json.dumps({"name": name, "tests": {}}))
            return slug(name)

    def delete_floor(self, floor):
        with self.lock:
            self._load(floor)
            if self.rec and self.rec["floor"] == slug(floor):
                raise DriveError("it is being recorded")
            if self.waiting and self.waiting["floor"] == slug(floor):
                self.waiting = None
            os.remove(self._path(floor))

    # ---- one test
    def start(self, floor, test):
        with self.lock:
            if test not in BY_ID:
                raise DriveError(f"no test called {test}")
            self._load(floor)
            if self.rec:
                raise DriveError("a test is being recorded: stop it first")
            self.waiting = None
            self.rec = {"floor": slug(floor), "test": test, "at": self.clock(), "builder": TrackBuilder()}
            self.listen(True)

    def _stop(self):
        rec, self.rec = self.rec, None
        self.listen(False)
        tr = rec["builder"].track()
        self.waiting = {"floor": rec["floor"], "test": rec["test"], "track": tr, "result": measure(BY_ID[rec["test"]], tr),
                        "checks": checks(BY_ID[rec["test"]], tr, done=True)}

    def stop(self):
        with self.lock:
            if self.rec:
                self._stop()
            if not self.waiting:
                raise DriveError("nothing is being recorded")
            return self.waiting["result"]

    def keep(self):
        """The driver is happy with it: saved over the older one. One that is not good enough is not."""
        with self.lock:
            w = self.waiting
            if not w:
                raise DriveError("nothing to keep")
            if not w["result"]["ok"]:
                raise DriveError(f"record it again: {w['result']['why']}")
            d, tr = self._load(w["floor"]), w["track"]
            d["tests"][w["test"]] = {"at": time.time(), "result": w["result"], "track": {
                k: [round(float(x), 3) for x in np.asarray(getattr(tr, k)) - (tr.t[0] if k == "t" else 0)]
                for k in ("t", "drive", "turn", "v", "w")}}
            write(self._path(w["floor"]), json.dumps(d))
            self.waiting = None

    def discard(self):
        with self.lock:
            if self.rec:
                self._stop()
            self.waiting = None

    # ---- the settings
    def _results(self, d):
        """Measured again from the samples: a better sum reaches the old recordings too."""
        return {i: r for i, x in d["tests"].items() if i in BY_ID
                if (r := measure(BY_ID[i], Track(**x["track"])))["ok"]}

    def _now(self):
        now = {**BRIDGE, **read_drive(self.drive_file)}
        values = self.nav()[1]
        now.update({k: values[k] for k in NAV if k in values})
        return now

    def table(self, floor):
        """[{name, now, new}] of what this floor's tests would set."""
        new, now = settings(self._results(self._load(floor))), self._now()
        return [{"name": k, "now": now.get(k), "new": new[k]} for k in (*NAV, *BRIDGE) if k in new]

    def _in_use(self, floor):
        """Are the settings of now the ones this floor's tests give?"""
        try:
            rows = self.table(floor)
        except (DriveError, KeyError, TypeError):
            return False
        return bool(rows) and all(r["now"] is not None and abs(r["now"] - r["new"]) < 1e-6 for r in rows)

    def _put(self, nav, bridge):
        if nav:
            code, body = self.save_nav(set_values(self.nav()[0], nav))
            if code != 200:
                raise DriveError(body.get("error", "nav.yaml was not saved"))
        if bridge:
            have = {**read_drive(self.drive_file), **bridge}
            write(self.drive_file, "# The Mega bridge's values from the drive calibration (web console)\n"
                  + yaml.safe_dump({k: v for k, v in have.items() if v is not None}))

    def apply(self, floor):
        with self.lock:
            new = {r["name"]: r["new"] for r in self.table(floor)}
            if not new:
                raise DriveError("no test kept yet on this floor")
            written = yaml.safe_load(self.nav()[0]) or {}
            had, was = read_drive(self.drive_file), read_calibrated(self.root)
            undo = {"nav": {k: written.get(k) for k in NAV if k in new}, "bridge": {k: had.get(k) for k in BRIDGE if k in new},
                    "floor": self._load(floor)["name"], "calibrated": was}
            write(os.path.join(self.dir, "undo.json"), json.dumps(undo))
            try:
                self._put({k: new[k] for k in NAV if k in new}, {k: new[k] for k in BRIDGE if k in new})
            except DriveError:                     # nothing was applied: nothing to undo
                os.remove(os.path.join(self.dir, "undo.json"))
                raise
            # calibrated once every setting was measured on it; a droid that was, still is with a few of another floor
            missing = sum(k not in new for k in (*NAV, *BRIDGE))
            if was or not missing:
                write_calibrated(self.root, {"name": undo["floor"], "at": time.time()})
            return {"calibrated": read_calibrated(self.root), "missing": missing}

    def edit(self, values):
        """Some settings changed by hand, on a droid calibrated already; undo() takes them back."""
        with self.lock:
            was = read_calibrated(self.root)
            if not was:
                raise DriveError("calibrate R2 first: then its settings can be edited")
            if self.rec:
                raise DriveError("a test is being recorded: stop it first")
            if not isinstance(values, dict) or not values:
                raise DriveError("nothing to change")
            for k, v in values.items():
                if k not in NAV and k not in BRIDGE:
                    raise DriveError(f"no setting called {k}")
                if not fits(k, v):
                    raise DriveError(f"{k} goes from {LIMITS[k][0]} to {LIMITS[k][1]}")
            written, had = yaml.safe_load(self.nav()[0]) or {}, read_drive(self.drive_file)
            undo = {"nav": {k: written.get(k) for k in NAV if k in values}, "bridge": {k: had.get(k) for k in BRIDGE if k in values},
                    "floor": "edited by hand", "calibrated": was}
            self._put({k: values[k] for k in NAV if k in values}, {k: values[k] for k in BRIDGE if k in values})
            write(os.path.join(self.dir, "undo.json"), json.dumps(undo))
            name = was["name"].removesuffix(" (edited)")[:31] + " (edited)"
            write_calibrated(self.root, {"name": name, "at": time.time()})

    def _undo(self):
        try:
            with open(os.path.join(self.dir, "undo.json"), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    def undo(self):
        with self.lock:
            u = self._undo()
            if not u:
                raise DriveError("nothing to undo")
            self._put(u["nav"], u["bridge"])
            if "calibrated" in u:
                write_calibrated(self.root, as_calibrated(u["calibrated"]))
            os.remove(os.path.join(self.dir, "undo.json"))

    # ---- for the console
    def _recording(self):
        """The test being recorded and, so far, what is measured and what it expects."""
        if not self.rec:
            return None
        tr = self.rec["builder"].track()
        return {"floor": self.rec["floor"], "test": self.rec["test"], "s": round(self.clock() - self.rec["at"], 1),
                "live": live(tr), "checks": checks(BY_ID[self.rec["test"]], tr)}

    def state(self, floor=None):
        with self.lock:
            w, u = self.waiting, self._undo()
            out = {"tests": [{"id": t.id, "title": t.title, "ask": t.ask} for t in TESTS], "floors": self.floors(),
                   "recording": self._recording(),
                   "waiting": w and {"floor": w["floor"], "test": w["test"], "checks": w["checks"], **w["result"]}, "undo": u and u.get("floor"),
                   "calibrated": read_calibrated(self.root)}
            now = self._now()
            out["settings"] = [{"name": k, "now": now.get(k), "limits": LIMITS[k], "usual": BRIDGE.get(k)} for k in (*NAV, *BRIDGE)]
            out["in_use"] = [f["id"] for f in out["floors"] if f["tests"] and self._in_use(f["id"])]
            if floor:
                d = self._load(floor)
                ok = self._results(d)
                out["floor"] = {"id": slug(floor), "name": d["name"], "table": self.table(floor),
                                "tests": {i: {"at": x["at"], **ok[i]} for i, x in d["tests"].items() if i in ok}}
            return out
