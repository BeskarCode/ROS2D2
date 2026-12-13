# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""POST /api/restart: restart ROS2D2 (systemd unit r2d2), refused while an automatic mode drives,
like power and mode. Apart from ROS so it can be tested: `run` restarts, `autonomous` says whether
an automatic mode drives the feet, `later(delay, fn)` runs fn after delay seconds."""
import subprocess

from r2_web.mode_api import DRIVING
from r2_web.power_api import _later

SERVICE = "r2d2"
DELAY_S = 0.5          # answer first: restarting stops this very server


def _restart():
    subprocess.run(["sudo", "-n", "systemctl", "restart", SERVICE], check=False)


class RestartJob:
    def __init__(self, run=_restart, autonomous=lambda: False, later=_later):
        self.run, self.autonomous, self.later = run, autonomous, later

    def request(self):
        if self.autonomous():
            return 409, {"error": DRIVING}
        self.later(DELAY_S, self.run)
        return 200, {"ok": True}
