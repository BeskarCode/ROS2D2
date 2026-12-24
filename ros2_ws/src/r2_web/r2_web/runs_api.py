# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The run history for Setup -> Runs: every automatic run run_recorder (r2_nav) saved in
~/r2_runs/<id>/ with bag/*.mcap, summary.json once it is made, "keep" when the user keeps it and
"recording" while it is being recorded.

  GET  /api/runs              {"runs": [{"id", "mode", "start", "duration_s", "end_reason", "last_why",
                               "distance_m", "sim", "keep", "bytes", "ready"}]}, newest first
  GET  /api/runs/<id>         its summary.json
  GET  /api/runs/<id>/bag     its .mcap, to replay it on a PC (tools/replay_run.py)
  POST /api/runs/<id>/keep    {"keep": true|false}: kept runs are never removed to make room
  POST /api/runs/<id>/delete  remove it (not the one being recorded)

An id is only what run_core.run_id() makes (the same pattern as run_core.valid_run_id): nothing
here ever reaches outside the runs folder."""
import json
import os
import re
import shutil

RUNS_ROOT = os.path.expanduser("~/r2_runs")
RUN_ID = re.compile(r"^\d{8}-\d{6}_[a-z]+$")          # = r2_nav/run_core.py RUN_ID
BAD_ID = (400, {"error": "not a run id"})
NO_RUN = (404, {"error": "no such run"})


class RunsApi:
    def __init__(self, root=RUNS_ROOT):
        self.root = root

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
            return 200, {"runs": []}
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
        return 200, {"runs": runs}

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
    return rest, ""
