# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""What Go forward, Patrol and Free roam do when the way ahead closes, before the slow search turn:
wait a moment (a person walking past moves on), then back up a little if something looks behind
and it is free there, then hand over to the search. Without ROS.

Go to a point keeps its own on_blocked (wait, reverse or turn) in nav_core.
"""
from dataclasses import dataclass

REVERSE_SPEED = 0.15     # m/s, as Go to a point backs up


@dataclass
class Rung:
    state: str           # "waiting" or "reversing"
    v: float
    hard_stop: bool
    why: str


class RecoveryLadder:
    def __init__(self, wait_s, reverse_max, reverse_speed=REVERSE_SPEED):
        self.wait_s, self.reverse_max, self.reverse_speed = wait_s, reverse_max, reverse_speed
        self.stage = None            # None (not running), "waiting" or "reversing"
        self.since = 0.0
        self.backed = 0.0

    @property
    def active(self):
        return self.stage is not None

    def start(self, now, skip_wait=False):
        """skip_wait: straight to backing up (it has already waited for something that appeared)."""
        self.stage, self.since, self.backed = ("reversing" if skip_wait else "waiting"), now, 0.0

    def stop(self):
        self.stage = None

    def step(self, now, dt, front_clear, rear_free):
        """The rung for this tick, or None: the way ahead opened, or the ladder is over (search)."""
        if self.stage is None or front_clear:
            self.stage = None
            return None
        if self.stage == "waiting":
            if now - self.since < self.wait_s - 1e-9:
                return Rung("waiting", 0.0, True, f"blocked ahead: waiting {self.wait_s:g} s before backing up")
            self.stage = "reversing"
        if self.backed < self.reverse_max - 1e-9 and rear_free:
            self.backed += self.reverse_speed * dt
            return Rung("reversing", -self.reverse_speed, True,
                        f"blocked ahead: backing up ({self.backed:.2f} of {self.reverse_max:g} m)")
        self.stage = None
        return None
