# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The run history's rules, without ROS: when an automatic run starts and stops (from /r2/mode),
its id (the folder under ~/r2_runs/), which old runs are removed, and whether there is room to
record. run_recorder_node.py does the work; the web console's runs_api.py checks ids the same way."""
import json
import math
import os
import re
import time

MIN_FREE_BYTES = 2 * 1024 ** 3          # no recording with less than 2 GB free on the card
MAX_RUNS, MAX_GB = 50, 5                # recorder.yaml says others (Setup -> Runs)
RUN_ID = re.compile(r"^\d{8}-\d{6}_[a-z]+$")


class RunNow:
    """How long the automatic mode has been on and how far R2 has gone with it, for Live (/r2/run). When it ends
    the last one stays, with on false."""

    def __init__(self):
        self.name, self.on, self.since, self.seconds, self.metres, self.last = "", False, 0.0, 0.0, 0.0, None

    def mode(self, value, now):
        """True when a mode went on, off or became another."""
        if (value or "") == (self.name if self.on else ""):
            return False
        if self.on:
            self.seconds = now - self.since
        self.on = bool(value)
        if value:
            self.name, self.since, self.seconds, self.metres, self.last = value, now, 0.0, 0.0, None
        return True

    def at(self, x, y):
        if self.on:
            if self.last is not None:
                self.metres += math.hypot(x - self.last[0], y - self.last[1])
            self.last = (x, y)

    def json(self, now):
        return json.dumps({"on": self.on, "mode": self.name, "s": round(now - self.since if self.on else self.seconds, 1),
                           "m": round(self.metres, 2)})


class RunTracker:
    """/r2/mode's values -> what to do. "" is off; any other value is a mode."""

    def __init__(self):
        self.current = ""

    def mode(self, value, now, reason=""):
        """[("start", mode)], [("stop", reason)], both in order when one mode follows another
        ("switched"), or [] when nothing changed. now is kept for the caller's records."""
        value = value or ""
        if value == self.current:
            return []
        out = []
        if self.current:
            out.append(("stop", reason if not value else "switched"))
        if value:
            out.append(("start", value))
        self.current = value
        return out


def run_id(mode, wall):
    """"20261224-103005_forward": the local time the run started and its mode."""
    return time.strftime("%Y%m%d-%H%M%S", time.localtime(wall)) + "_" + mode


def valid_run_id(text):
    """Only ids run_id() makes: no slashes, dots or anything that leaves ~/r2_runs/."""
    return isinstance(text, str) and RUN_ID.match(text) is not None


def limits(cfg):
    """(max_runs, max_gb) of a recorder.yaml; the default for one that is not a number of 0 or more."""
    def ok(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0
    runs, gb = cfg.get("max_runs"), cfg.get("max_gb")
    return (runs if ok(runs) else MAX_RUNS), (gb if ok(gb) else MAX_GB)


def to_delete(runs, max_runs=50, max_bytes=5 * 1024 ** 3):
    """runs: [{"id", "bytes", "keep"}], newest first. The ids to remove so that the runs not
    marked keep stay within max_runs and max_bytes (the newest win); a kept run never goes."""
    gone, count, total = [], 0, 0
    for r in runs:
        if r.get("keep"):
            continue
        if count + 1 > max_runs or total + r["bytes"] > max_bytes:
            gone.append(r["id"])
            continue
        count += 1
        total += r["bytes"]
    return gone


LOG = "log.json"                        # beside the runs: a line for each real run ever made


def read_log(root):
    """{id: {"mode", "start", "s", "m"}} of every real run (never the simulator's), also those removed since."""
    try:
        with open(os.path.join(root, LOG), encoding="utf-8") as f:
            log = json.load(f)
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in log.items() if valid_run_id(k) and isinstance(v, dict)} if isinstance(log, dict) else {}


def update_log(root):
    """Adds the runs that are not in the log yet: call it before old runs are removed. Returns the log."""
    log, new = read_log(root), False
    for rid in sorted(os.listdir(root)):
        if not valid_run_id(rid) or rid in log:
            continue
        try:
            with open(os.path.join(root, rid, "summary.json"), encoding="utf-8") as f:
                h = json.load(f)["header"]
        except (OSError, ValueError, KeyError, TypeError):
            continue                           # being recorded, or broken: it may come later
        if h.get("sim"):
            continue
        s, m = (x if isinstance(x, (int, float)) and math.isfinite(x) else 0 for x in (h.get("duration_s"), h.get("distance_m")))
        log[rid] = {"mode": h.get("mode") or rid.split("_", 1)[1], "start": h.get("start"), "s": round(s, 1), "m": round(m, 2)}
        new = True
    if new:
        tmp = os.path.join(root, LOG + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(log, f, allow_nan=False, separators=(",", ":"))
        os.replace(tmp, os.path.join(root, LOG))
    return log


def totals(log):
    """What R2 has done by itself: {"runs", "s", "m", "longest_s", "longest_m", "modes": {mode: the same}}."""
    def add(rows):
        return {"runs": len(rows), "s": round(sum(r.get("s", 0) for r in rows), 1), "m": round(sum(r.get("m", 0) for r in rows), 1),
                "longest_s": max((r.get("s", 0) for r in rows), default=0), "longest_m": max((r.get("m", 0) for r in rows), default=0)}
    rows = list(log.values())
    by = {}
    for r in rows:
        by.setdefault(r.get("mode") or "?", []).append(r)
    return {**add(rows), "modes": {m: add(v) for m, v in sorted(by.items())}}


def can_record(free_bytes):
    return free_bytes >= MIN_FREE_BYTES
