# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Setup -> System -> Raspberry Pi: switch ROS2D2 between the real droid and the simulation, through
the root script /usr/local/sbin/r2-mode (setup/install_power.sh). It sets or clears sim:=true in
R2D2_ARGS (/etc/default/r2d2, the r2d2 service's settings), leaves any other argument as it is, and
restarts ROS2D2. Apart from ROS so it can be tested: `run` runs the helper and returns (exit code,
output), `read` gives the settings file's text, `autonomous` says whether an automatic mode drives
the feet, `later(delay, fn)` runs fn after delay seconds.

The map switch (SlamJob) goes the same way: slam:=off|mapping|localize and map:=<name> in R2D2_ARGS,
which dome_tracker.launch.py hands to slam.launch.py and nav.launch.py (map_nav)."""
import shlex
import threading

from ament_index_python.packages import PackageNotFoundError, get_package_share_directory

from r2_nav.route_core import list_maps, map_name_ok
from r2_web.power_api import _later, run_helper

HELPER = "/usr/local/sbin/r2-mode"
SETTINGS = "/etc/default/r2d2"
MODES = ("sim", "real")
DELAY_S = 1.0          # the answer reaches the browser before ROS2D2 (and this server) restarts
DRIVING = "an automatic mode is driving: stop it first"
NOT_INSTALLED = "not installed: run setup/install_power.sh on the Pi once"
SLAMS = ("off", "mapping", "localize")
OLD_SUDOERS = "the map switch is not installed yet: run setup/install_power.sh on the Pi again"
NO_RF2O = "mapping needs rf2o, or map while in Free roam"
SWITCHING = "already switching: ROS2D2 is restarting"


class Switch:
    """One switch at a time for ModeJob and SlamJob (both rewrite R2D2_ARGS and restart ROS2D2): the
    web server gives both the same one. `busy` is what was asked; `error` the last failed run's output
    and `kind` whose it was ("mode" or "slam"): each job's GET reports only its own."""

    def __init__(self):
        self.lock = threading.Lock()
        self.busy = None
        self.error = ""
        self.kind = None

    def apply(self, run, args, kind=None):
        """Runs the helper (after the answer). On success ROS2D2 restarts; on failure the switch is
        free again and the error stays for GET, so one failure does not refuse every later switch."""
        code, out = run(args)
        if code != 0:
            with self.lock:
                self.busy = None
                self.error, self.kind = out or f"r2-mode exited with {code}", kind

    def error_of(self, kind):
        """The last failure, if it was a switch of this kind."""
        return self.error if self.kind == kind else ""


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


def slam_of(text):
    """{"slam": "off"|"mapping"|"localize", "map": name} from R2D2_ARGS (map only with localize)."""
    slam, name = "off", ""
    for a in args_of(text):
        if a.startswith("slam:="):
            slam = a[len("slam:="):]
        elif a.startswith("map:="):
            name = a[len("map:="):]
    if slam not in SLAMS:
        slam = "off"
    return {"slam": slam, "map": name if slam == "localize" else ""}


def _has_rf2o():
    try:
        get_package_share_directory("rf2o_laser_odometry")
        return True
    except PackageNotFoundError:
        return False


def _read():
    try:
        with open(SETTINGS, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


class ModeJob:
    """GET /api/system/mode; POST /api/system/mode {"mode": "sim" | "real"}."""

    def __init__(self, run=lambda arg: run_helper(arg, helper=HELPER), read=_read,
                 autonomous=lambda: False, later=_later, switch=None):
        self.run, self.read, self.autonomous, self.later = run, read, autonomous, later
        self.switch = switch or Switch()

    def get(self):
        text = self.read()
        body = {"mode": mode_of(text), "args": " ".join(args_of(text))}
        if self.switch.error_of("mode"):
            body["error"] = self.switch.error_of("mode")
        return 200, body

    def request(self, mode):
        if not isinstance(mode, str) or mode not in MODES:
            return 400, {"error": "mode must be sim or real"}
        with self.switch.lock:
            if self.switch.busy:
                return 409, {"error": SWITCHING}
            if mode_of(self.read()) == mode:
                return 200, {"ok": True, "mode": mode, "unchanged": True}
            if self.autonomous():
                return 409, {"error": DRIVING}
            code, out = self.run("check")       # the sudo rule is there (or sudo asks for a password)
            if code != 0:
                return 409, {"error": NOT_INSTALLED if "sudo" in out or "password" in out else out}
            self.switch.busy, self.switch.error = mode, ""
        self.later(DELAY_S, lambda: self.switch.apply(self.run, mode, "mode"))
        return 200, {"ok": True, "mode": mode}


class SlamJob:
    """GET /api/system/slam; POST /api/system/slam {"slam": "off" | "mapping" | "localize", "map": name}.
    Like ModeJob: answers first, then r2-mode rewrites R2D2_ARGS and restarts ROS2D2."""

    def __init__(self, run=lambda args: run_helper(args, helper=HELPER), read=_read,
                 autonomous=lambda: False, later=_later, has_rf2o=None, maps=list_maps, switch=None):
        self.run, self.read, self.autonomous, self.later, self.maps = run, read, autonomous, later, maps
        self.has_rf2o = _has_rf2o() if has_rf2o is None else has_rf2o
        self.switch = switch or Switch()

    def get(self):
        body = {**slam_of(self.read()), "maps": self.maps()}
        if self.switch.error_of("slam"):
            body["error"] = self.switch.error_of("slam")
        return 200, body

    def request(self, slam, name):
        if not isinstance(slam, str) or slam not in SLAMS:
            return 400, {"error": "slam must be off, mapping or localize"}
        if slam != "localize":
            name = ""
        elif not map_name_ok(name):
            return 400, {"error": "bad map name: lower-case letters, digits, '_' and '-', up to 32"}
        elif name not in self.maps():                # localize on a missing map: slam_toolbox would fail to load
            return 404, {"error": f"no saved map {name}"}
        with self.switch.lock:
            if self.switch.busy:
                return 409, {"error": SWITCHING}
            if slam_of(self.read()) == {"slam": slam, "map": name}:
                return 200, {"ok": True, "slam": slam, "map": name, "unchanged": True}
            if self.autonomous():
                return 409, {"error": DRIVING}
            code, out = self.run(("check",))    # the sudo rule is there (or sudo asks for a password)
            if code != 0:
                return 409, {"error": NOT_INSTALLED if "sudo" in out or "password" in out else out}
            if self.run(("slam-check",))[0] != 0:  # a rule (and r2-mode) from before the map switch
                return 409, {"error": OLD_SUDOERS}
            self.switch.busy, self.switch.error = slam, ""
        args = ("slam-localize", name) if slam == "localize" else ("slam-" + slam,)
        self.later(DELAY_S, lambda: self.switch.apply(self.run, args, "slam"))
        body = {"ok": True, "slam": slam, "map": name}
        if slam == "mapping" and not self.has_rf2o:
            body["warning"] = NO_RF2O
        return 200, body
