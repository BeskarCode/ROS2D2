# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""POST /api/system/clock {"t": the browser's time, s since 1970}: inside the droid the Pi has no
internet and (a Pi 4) no clock with a battery, so it starts from the time it had when it went off.
The console's browser has the right time: when the Pi's is a minute or more off, the root script
/usr/local/sbin/r2-clock (setup/install_power.sh) sets it. Not while an automatic mode drives: the
nodes time their messages with this clock."""
import math
import time

from r2_web.power_api import run_helper

HELPER = "/usr/local/sbin/r2-clock"
TOLERANCE_S = 60.0
FIRST, LAST = 1_767_225_600, 4_102_358_400      # 2026-01-01 .. 2099-12-31, as r2-clock takes it
DRIVING = "an automatic mode is driving: the clock is set once it stops"
NOT_INSTALLED = "not installed: run setup/install_power.sh on the Pi once"


def _run(args):
    return run_helper(args, helper=HELPER)


class ClockJob:
    def __init__(self, run=_run, now=time.time, autonomous=lambda: False):
        self.run, self.now, self.autonomous = run, now, autonomous

    def request(self, t):
        if isinstance(t, bool) or not isinstance(t, (int, float)) or not math.isfinite(t) or not FIRST <= t <= LAST:
            return 400, {"error": "t must be the browser's time in seconds since 1970"}
        off = t - self.now()
        if abs(off) < TOLERANCE_S:
            return 200, {"ok": True, "changed": False, "off_s": off}
        if self.autonomous():
            return 409, {"error": DRIVING}
        sec = int(round(t))
        code, out = self.run(("set", str(sec)))
        if code != 0:
            return 409, {"error": NOT_INSTALLED if "sudo" in out or "password" in out else out}
        return 200, {"ok": True, "changed": True, "off_s": sec - (t - off)}
