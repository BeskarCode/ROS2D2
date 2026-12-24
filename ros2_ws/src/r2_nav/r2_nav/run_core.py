# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The run history's rules, without ROS: when an automatic run starts and stops (from /r2/mode),
its id (the folder under ~/r2_runs/), which old runs are removed, and whether there is room to
record. run_recorder_node.py does the work; the web console's runs_api.py checks ids the same way."""
import math
import re
import time

MIN_FREE_BYTES = 2 * 1024 ** 3          # no recording with less than 2 GB free on the card
MAX_RUNS, MAX_GB = 50, 5                # recorder.yaml says others (Setup -> Runs)
RUN_ID = re.compile(r"^\d{8}-\d{6}_[a-z]+$")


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


def can_record(free_bytes):
    return free_bytes >= MIN_FREE_BYTES
