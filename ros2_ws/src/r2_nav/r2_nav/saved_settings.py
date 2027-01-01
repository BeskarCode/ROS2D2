# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""How R2 moves, saved under a name, to go back to it when the new settings are worse. No ROS here.

  ~/.config/ros2d2/saved/<name>.json   {"name", "at", "nav": nav.yaml's text, "drive": drive.yaml's values,
                                        "calibrated": the calibration they came from (drive_store)}

"calibrated": false marks another droid's, imported: with them in use this droid counts as not calibrated.
Loading one keeps what was in use first, as BEFORE: there is always a way back."""
import json
import os
import threading
import time

import yaml

from r2_nav.drive_store import BRIDGE, ROOT, DriveError, as_calibrated, good_drive, read_calibrated, read_drive, slug, write, write_calibrated
from r2_nav.nav_core import NavConfigError, parse_nav

BEFORE = "Before the last load"
MAX_SAVED = 30
KIND = "ROS2D2 motion settings"       # what an exported file says it is


def flat(cfg, pre=""):
    """{'max_speed': 0.3, 'wander.radius': 2, ...}: the lists stay whole."""
    out = {}
    for k, v in cfg.items():
        out.update(flat(v, f"{pre}{k}.") if isinstance(v, dict) else {pre + k: v})
    return out


class SavedSettings:
    """nav: () -> nav.yaml's text; save_nav: text -> (code, body)."""

    def __init__(self, nav, save_nav, root=ROOT, clock=time.time):
        self.nav, self.save_nav, self.clock = nav, save_nav, clock
        self.root = root
        self.dir, self.drive_file = os.path.join(root, "saved"), os.path.join(root, "drive.yaml")
        self.lock = threading.RLock()

    def _path(self, name):
        return os.path.join(self.dir, slug(name) + ".json")

    def _read(self, id_):
        try:
            with open(self._path(id_), encoding="utf-8") as f:
                d = json.load(f)
            out = {"name": str(d["name"]), "at": float(d["at"]), "nav": str(d["nav"]), "drive": good_drive(dict(d["drive"]))}
            return {**out, "calibrated": d["calibrated"]} if "calibrated" in d else out
        except (OSError, ValueError, KeyError, TypeError):
            raise DriveError(f"no saved settings called {id_}") from None

    def _values(self, nav, drive):
        try:
            return {**flat(parse_nav(nav)), **BRIDGE, **drive}
        except NavConfigError as e:
            raise DriveError(f"these settings do not fit this version: {e}") from None

    def _changes(self, d):
        now, then = self._values(self.nav(), read_drive(self.drive_file)), self._values(d["nav"], d["drive"])
        return [{"name": k, "now": now.get(k), "saved": then.get(k)} for k in {**now, **then} if now.get(k) != then.get(k)]

    def list(self):
        """Newest first, each with what would change by loading it ([]: in use now)."""
        with self.lock:
            out = []
            for f in os.listdir(self.dir) if os.path.isdir(self.dir) else []:
                if not f.endswith(".json"):
                    continue
                row = {"id": f[:-5]}
                try:
                    d = self._read(row["id"])
                    row.update(name=d["name"], at=d["at"])
                    row["changes"], row["values"] = self._changes(d), self._values(d["nav"], d["drive"])
                    row["calibrated"] = bool(as_calibrated(d["calibrated"]) if "calibrated" in d else read_calibrated(self.root))
                except DriveError as e:
                    row = {"name": row["id"], "at": 0, "changes": None, **row, "error": str(e)}
                out.append(row)
            return sorted(out, key=lambda r: -r["at"])

    def now(self):
        """Every setting in use: what the saved ones are compared with."""
        with self.lock:
            try:
                return self._values(self.nav(), read_drive(self.drive_file))
            except DriveError:
                return {}

    def save(self, name, replace=False):
        return self._keep(name, replace, {"at": self.clock(), "nav": self.nav(), "drive": read_drive(self.drive_file),
                                          "calibrated": read_calibrated(self.root)})

    def export(self, id_):
        with self.lock:
            return {"kind": KIND, **self._read(id_)}

    def import_(self, data, this_droid=False, replace=False):
        """An exported file, kept with the rest under its name; nothing is used until it is loaded."""
        if not isinstance(data, dict) or data.get("kind") != KIND:
            raise DriveError("that file is not settings exported from ROS2D2")
        nav, drive, at = data.get("nav"), data.get("drive"), data.get("at")
        if not isinstance(nav, str) or not isinstance(drive, dict):
            raise DriveError("that file is incomplete")
        if good_drive(drive) != drive:
            raise DriveError("that file has motor values out of their limits")
        self._values(nav, drive)                   # refused here if it does not fit this version
        with self.lock:
            c = as_calibrated(data.get("calibrated")) if this_droid else None
            id_ = self._keep(data.get("name") or "", replace, {"at": at if isinstance(at, (int, float)) else self.clock(),
                                                               "nav": nav, "drive": drive, "calibrated": c or False})
            if c and not self._changes(self._read(id_)):      # the ones in use already: nothing to load
                write_calibrated(self.root, c)
            return id_

    def _keep(self, name, replace, what):
        with self.lock:
            name = " ".join(str(name).split())[:40]
            path = self._path(name)
            if os.path.exists(path):
                if not replace:
                    raise DriveError("there are settings with that name already")
            elif name != BEFORE and sum(r["name"] != BEFORE for r in self.list()) >= MAX_SAVED:
                raise DriveError(f"{MAX_SAVED} at most: delete one")
            write(path, json.dumps({"name": name, **what}))
            return slug(name)

    def load(self, id_):
        """-> what changed. A file that does not fit is refused before anything is touched."""
        with self.lock:
            d = self._read(id_)
            changes = self._changes(d)
            if not changes:
                return []
            self.save(BEFORE, replace=True)
            code, body = self.save_nav(d["nav"])
            if code != 200:
                raise DriveError(body.get("error", "nav.yaml was not saved"))
            write(self.drive_file, "# The Mega bridge's values, from saved settings (web console)\n" + yaml.safe_dump(d["drive"]))
            if "calibrated" in d:
                write_calibrated(self.root, as_calibrated(d["calibrated"]))
            elif read_calibrated(self.root):       # saved before this was written down: this droid's all the same
                write_calibrated(self.root, {"name": d["name"], "at": d["at"]})
            return changes

    def delete(self, id_):
        with self.lock:
            path = self._path(id_)
            if not os.path.exists(path):
                raise DriveError(f"no saved settings called {id_}")
            os.remove(path)
