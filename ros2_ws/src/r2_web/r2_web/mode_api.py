# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Setup -> System -> Raspberry Pi: switch ROS2D2 between the real droid and the simulation, through
the root script /usr/local/sbin/r2-mode (setup/install_power.sh). It sets or clears sim:=true in
R2D2_ARGS (/etc/default/r2d2, the r2d2 service's settings), leaves any other argument as it is, and
restarts ROS2D2. Apart from ROS so it can be tested: `run` runs the helper and returns (exit code,
output), `read` gives the settings file's text, `autonomous` says whether an automatic mode drives
the feet, `later(delay, fn)` runs fn after delay seconds."""
import shlex
import threading

from r2_web.power_api import _later, run_helper

HELPER = "/usr/local/sbin/r2-mode"
SETTINGS = "/etc/default/r2d2"
MODES = ("sim", "real")
DELAY_S = 1.0          # the answer reaches the browser before ROS2D2 (and this server) restarts
DRIVING = "an automatic mode is driving: stop it first"
NOT_INSTALLED = "not installed: run setup/install_power.sh on the Pi once"


def args_of(text):
    """R2D2_ARGS from the settings file's text, as a list (the last line that sets it counts)."""
    args = []
    for line in (text or "").splitlines():
        line = line.strip()
        if line.startswith("R2D2_ARGS="):
            try:
                v = shlex.split(line[len("R2D2_ARGS="):])
            except ValueError:
                v = []
            args = " ".join(v).split()
    return args


def mode_of(text):
    """'sim' when R2D2_ARGS has sim:=true, else 'real' (also with no file: the droid)."""
    return "sim" if any(a.lower() == "sim:=true" for a in args_of(text)) else "real"


def _read():
    try:
        with open(SETTINGS, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


class ModeJob:
    """GET /api/system/mode; POST /api/system/mode {"mode": "sim" | "real"}."""

    def __init__(self, run=lambda arg: run_helper(arg, helper=HELPER), read=_read,
                 autonomous=lambda: False, later=_later):
        self.run, self.read, self.autonomous, self.later = run, read, autonomous, later
        self.lock = threading.Lock()
        self.requested = None

    def get(self):
        text = self.read()
        return 200, {"mode": mode_of(text), "args": " ".join(args_of(text))}

    def request(self, mode):
        if not isinstance(mode, str) or mode not in MODES:
            return 400, {"error": "mode must be sim or real"}
        with self.lock:
            if self.requested:
                return 409, {"error": "already switching: ROS2D2 is restarting"}
            if mode_of(self.read()) == mode:
                return 200, {"ok": True, "mode": mode, "unchanged": True}
            if self.autonomous():
                return 409, {"error": DRIVING}
            code, out = self.run("check")       # the sudo rule is there (or sudo asks for a password)
            if code != 0:
                return 409, {"error": NOT_INSTALLED if "sudo" in out or "password" in out else out}
            self.requested = mode
        self.later(DELAY_S, lambda: self.run(mode))
        return 200, {"ok": True, "mode": mode}
