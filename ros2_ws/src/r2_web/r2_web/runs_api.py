# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The run history for Setup -> Runs: every automatic run run_recorder (r2_nav) saved in
~/r2_runs/<id>/ with bag/*.mcap, summary.json once it is made, "keep" when the user keeps it and
"recording" while it is being recorded.

  GET  /api/runs              {"runs": [{"id", "mode", "start", "duration_s", "end_reason", "last_why",
                               "distance_m", "sim", "keep", "bytes", "ready"}]}, newest first
                              "totals": {"runs", "s", "m", "longest_s", "longest_m", "modes": {mode: the same}}
                              (real runs only, also those removed since)
                              and "limits": {"max_runs", "max_gb", "runs", "bytes" (what counts for
                              them now), "kept" (runs that do not count)}
  POST /api/runs/limits       {"max_runs", "max_gb"}: how many runs the Pi keeps, saved in recorder.yaml.
                              If that removes runs it only answers which ("would_remove"); sent again
                              with "remove": those ids, it saves and removes them
  GET  /api/runs/<id>         its summary.json
  GET  /api/goals             every run ever made (mode, start, s, m), for the trophies
  GET  /api/runs/<id>/bag     its .mcap, to replay it on a PC (tools/replay_run.py); also as
                              /api/runs/<id>/<id>.mcap, and by parts (Range), as Lichtblick reads it
  POST /api/runs/<id>/keep    {"keep": true|false}: kept runs are never removed to make room
  POST /api/runs/<id>/delete  remove it (not the one being recorded)

An id is only what run_core.run_id() makes (the same pattern as run_core.valid_run_id): nothing
here ever reaches outside the runs folder."""
import json
import math
import os
import re
import shutil

import yaml

from r2_nav.run_core import limits, read_log, to_delete, totals, update_log
from r2_nav.run_recorder_node import USER_CONFIG, load_config

RUNS_ROOT = os.path.expanduser("~/r2_runs")
RUN_ID = re.compile(r"^\d{8}-\d{6}_[a-z]+$")          # = r2_nav/run_core.py RUN_ID
BAD_ID = (400, {"error": "not a run id"})
NO_RUN = (404, {"error": "no such run"})
GB = 1024 ** 3
TOP_RUNS, TOP_GB = 1000, 50             # the most the console takes


class RunsApi:
    def __init__(self, root=RUNS_ROOT, default="", user=USER_CONFIG):
        """default, user: the package's recorder.yaml and the user's (the limits)."""
        self.root, self.default, self.user = root, default, user

    def _dir(self, rid):
        """(None, path) for an existing run, else (error, None)."""
        if not isinstance(rid, str) or not RUN_ID.match(rid):
            return BAD_ID, None
        path = os.path.join(self.root, rid)
        return (None, path) if os.path.isdir(path) else (NO_RUN, None)

    @staticmethod
    def _mcap(path):
        bag = os.path.join(path, "bag")
        try:
            names = sorted(n for n in os.listdir(bag) if n.endswith(".mcap"))
        except OSError:
            return None
        if not names or os.path.getsize(os.path.join(bag, names[0])) == 0:
            return None                  # cut before anything was written: nothing to download
        return os.path.join(bag, names[0])

    @staticmethod
    def _bytes(path):
        total = 0
        for base, _, files in os.walk(path):
            for f in files:
                try:
                    total += os.path.getsize(os.path.join(base, f))
                except OSError:
                    pass
        return total

    def list(self):
        try:
            ids = sorted((n for n in os.listdir(self.root) if RUN_ID.match(n)), reverse=True)
        except OSError:
            ids = []
        runs = []
        for rid in ids:
            path = os.path.join(self.root, rid)
            head = {}
            try:
                with open(os.path.join(path, "summary.json"), encoding="utf-8") as f:
                    head = json.load(f).get("header", {})
                ready = True
            except (OSError, ValueError):
                ready = False
            runs.append({"id": rid, "mode": head.get("mode") or rid.split("_", 1)[1],
                         "start": head.get("start"), "duration_s": head.get("duration_s"),
                         "end_reason": head.get("end_reason"), "distance_m": head.get("distance_m"),
                         "last_why": head.get("last_why", ""), "sim": head.get("sim"), "keep": os.path.exists(os.path.join(path, "keep")),
                         "bytes": self._bytes(path), "ready": ready,
                         "bag": self._mcap(path) is not None})
        max_runs, max_gb = self._limits()
        counted = [r for r in runs if not r["keep"]]
        return 200, {"runs": runs, "totals": self._totals(), "limits": {
            "max_runs": max_runs, "max_gb": max_gb, "runs": len(counted),
            "bytes": sum(r["bytes"] for r in counted), "kept": len(runs) - len(counted)}}

    def goals(self):
        """Every real run ever made, for the trophies; here: its recording is still on the Pi."""
        try:
            log = update_log(self.root)
        except OSError:
            log = read_log(self.root)
        return 200, {"runs": [{"id": i, "mode": r.get("mode") or "?", "start": r["start"], "s": r.get("s", 0), "m": r.get("m", 0),
                               "here": os.path.isfile(os.path.join(self.root, i, "summary.json"))}
                              for i, r in log.items() if isinstance(r.get("start"), (int, float))]}

    def _totals(self):
        """Time and distance R2 has driven by itself, all and by mode, also in runs already removed."""
        try:
            return totals(update_log(self.root))
        except OSError:                        # no folder yet, or it cannot write: what was there
            return totals(read_log(self.root))

    def _limits(self):
        try:
            return limits(load_config(self.default, self.user))
        except Exception:                      # no file, or a broken one: the recorder's defaults too
            return limits({})

    def _over(self, max_runs, max_gb):
        """The ids that would go with these limits, as the recorder picks them (newest first)."""
        runs = [r for r in self.list()[1]["runs"] if not os.path.exists(os.path.join(self.root, r["id"], "recording"))]
        return to_delete(runs, max_runs, max_gb * GB)

    def set_limits(self, body):
        """Nothing is saved nor removed until the caller has sent back the ids it would remove."""
        if not isinstance(body, dict):
            return 400, {"error": "not saved: it needs max_runs and max_gb"}
        runs, gb, confirmed = body.get("max_runs"), body.get("max_gb"), body.get("remove", [])
        if isinstance(runs, bool) or not isinstance(runs, int) or not 1 <= runs <= TOP_RUNS:
            return 400, {"error": f"not saved: the number of runs must be a whole number from 1 to {TOP_RUNS}"}
        if isinstance(gb, bool) or not isinstance(gb, (int, float)) or not math.isfinite(gb) or not 0.1 <= gb <= TOP_GB:
            return 400, {"error": f"not saved: the GB must be from 0.1 to {TOP_GB}"}
        if not isinstance(confirmed, list):
            return 400, {"error": "not saved: remove must be a list of run ids"}
        gone = self._over(runs, gb)
        if not set(gone) <= {c for c in confirmed if isinstance(c, str)}:
            return 200, {"ok": False, "would_remove": gone}
        error = self._save({"max_runs": runs, "max_gb": gb})
        if error:
            return 400, {"error": f"not saved: {error}"}
        for rid in gone:
            shutil.rmtree(os.path.join(self.root, rid), ignore_errors=True)
        return 200, {"ok": True, "removed": gone}

    def _save(self, fields):
        """Those lines of the user's recorder.yaml, the rest as it is. Returns an error text, or None."""
        text = ""
        try:
            if os.path.exists(self.user):
                with open(self.user, encoding="utf-8") as f:
                    text = f.read()
            if not isinstance(yaml.safe_load(text) or {}, dict):
                return f"{self.user} is not a list of settings: fix it by hand"
            for key, v in fields.items():
                line = f"{key}: {v}"
                text, n = re.subn(rf"^{key}:.*$", line, text, count=1, flags=re.M)
                if not n:
                    text += ("" if not text or text.endswith("\n") else "\n") + line + "\n"
            new = yaml.safe_load(text)
            if any(new.get(k) != v for k, v in fields.items()):
                return f"{self.user} is written in a way the console cannot change: edit it by hand"
            os.makedirs(os.path.dirname(self.user), exist_ok=True)
            with open(f"{self.user}.tmp", "w", encoding="utf-8") as f:
                f.write(text)
            os.replace(f"{self.user}.tmp", self.user)
        except yaml.YAMLError:
            return f"{self.user} has a mistake: fix it by hand"
        except OSError as e:
            return str(e)
        return None

    def summary(self, rid):
        err, path = self._dir(rid)
        if err:
            return err
        try:
            with open(os.path.join(path, "summary.json"), encoding="utf-8") as f:
                return 200, json.load(f)
        except (OSError, ValueError):
            return 404, {"error": "no summary yet: the run is being recorded or summarized"}

    def bag_path(self, rid):
        err, path = self._dir(rid)
        if err:
            return err
        mcap = self._mcap(path)
        return (200, mcap) if mcap else (404, {"error": "this run has no bag"})

    def keep(self, rid, on):
        err, path = self._dir(rid)
        if err:
            return err
        mark = os.path.join(path, "keep")
        if on:
            open(mark, "w").close()
        elif os.path.exists(mark):
            os.remove(mark)
        return 200, {"ok": True}

    def delete(self, rid):
        err, path = self._dir(rid)
        if err:
            return err
        if os.path.exists(os.path.join(path, "recording")):
            return 409, {"error": "this run is being recorded: switch the mode off first"}
        self._totals()                         # it still counts in what R2 has driven
        shutil.rmtree(path, ignore_errors=True)
        return 200, {"ok": True}


def runs_route(path):
    """"/api/runs[/<id>[/<action>]]" -> (id, action), "" when missing; None for any other path.
    The id is checked by RunsApi (a slash in it is refused there)."""
    path = path.split("?")[0]
    if path == "/api/runs":
        return "", ""
    if not path.startswith("/api/runs/"):
        return None
    rest = path[len("/api/runs/"):]
    if "/" in rest:
        rid, action = rest.rsplit("/", 1)
        if action in ("bag", "keep", "delete"):
            return rid, action
        if action == rid + ".mcap":            # Lichtblick knows a recording by the end of its address
            return rid, "bag"
    return rest, ""


def byte_range(header, size):
    """A Range header -> (first, last) bytes to send; None: all the file (no header, or not one plain
    range); False: outside the file (416)."""
    m = re.fullmatch(r"bytes=(\d*)-(\d*)", (header or "").strip())
    if not m or not (m[1] or m[2]):
        return None
    if not m[1]:                               # the last n bytes
        n = min(int(m[2]), size)
        return (size - n, size - 1) if n else False
    first, last = int(m[1]), min(int(m[2] or size - 1), size - 1)
    if m[2] and int(m[2]) < first:
        return None
    return (first, last) if first < size else False
