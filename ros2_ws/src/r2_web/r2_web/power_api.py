# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Setup -> System -> Raspberry Pi: Restart and Shut down, through the root script
/usr/local/sbin/r2-power (setup/install_power.sh). Apart from ROS so it can be tested: `run` runs
the helper and returns (exit code, output), `autonomous` says whether an automatic mode drives the
feet, `stop_motor` stops the lidar's motor, `later(delay, fn)` runs fn after delay seconds."""
import subprocess
import threading

HELPER = "/usr/local/sbin/r2-power"
ACTIONS = ("poweroff", "reboot")
DELAY_S = 1.0          # the answer reaches the browser before the Pi goes
DRIVING = "an automatic mode is driving: stop it first"
NOT_INSTALLED = "not installed: run setup/install_power.sh on the Pi once"


def run_helper(args, timeout=15, helper=HELPER):
    """sudo -n helper args...: a str is one argument, a tuple several. Returns (exit code, output)."""
    argv = [args] if isinstance(args, str) else list(args)
    try:
        p = subprocess.run(["sudo", "-n", helper, *argv], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)
    return p.returncode, (p.stdout.strip() or p.stderr.strip())


def _later(delay, fn):
    t = threading.Timer(delay, fn)
    t.daemon = True
    t.start()


class PowerJob:
    """POST /api/system/power {"action": "poweroff" | "reboot"}; once asked, nothing more is taken."""

    def __init__(self, run=run_helper, autonomous=lambda: False, stop_motor=lambda: None, later=_later):
        self.run, self.autonomous, self.stop_motor, self.later = run, autonomous, stop_motor, later
        self.lock = threading.Lock()
        self.requested = None

    def request(self, action):
        if not isinstance(action, str) or action not in ACTIONS:
            return 400, {"error": "action must be poweroff or reboot"}
        with self.lock:
            if self.requested:
                return 409, {"error": "already shutting down"}
            if self.autonomous():
                return 409, {"error": DRIVING}
            code, out = self.run("check")       # the sudo rule is there (or sudo asks for a password)
            if code != 0:
                return 409, {"error": NOT_INSTALLED if "sudo" in out or "password" in out else out}
            self.requested = action
        self.stop_motor()
        self.later(DELAY_S, lambda: self.run(action))
        return 200, {"ok": True, "action": action}
