# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""What the IMU node counts and tells the console (pure: no ROS).

Stats keeps the last second: frames a second, the strongest knock (acceleration without gravity) and the
chip's raw roll and pitch for "Level here". status() is the /imu/status JSON. sim_sample() is a pretend
BNO085 (simulate:=true) that moves like the console's mock: to try the tab with no board.
"""

import json
import math
from collections import deque

from r2_imu_bno085.calib import G, linear_accel
from r2_imu_bno085.rvc import Sample

WINDOW = 1.0      # seconds


class Stats:
    def __init__(self):
        self._frames = deque()      # (t, |linear acceleration|)
        self._raw = deque()         # (t, roll, pitch) of the chip

    @staticmethod
    def _trim(q, now):
        while q and q[0][0] <= now - WINDOW:
            q.popleft()

    def frame(self, t, r2_pitch, r2_roll, accel_r2):
        """Count a frame; returns its acceleration without gravity (R2's axes, m/s²)."""
        lin = linear_accel(r2_pitch, r2_roll, accel_r2)
        self._frames.append((t, math.sqrt(sum(v * v for v in lin))))
        self._trim(self._frames, t)
        return lin

    def raw(self, t, roll, pitch):
        self._raw.append((t, roll, pitch))
        self._trim(self._raw, t)

    def fps(self, now):
        self._trim(self._frames, now)
        return len(self._frames)

    def bump(self, now):
        self._trim(self._frames, now)
        return max((m for _, m in self._frames), default=0.0)

    def last_second(self, now):
        self._trim(self._raw, now)
        return [(r, p) for _, r, p in self._raw]


class Impact:
    """R2 hit something: a sudden change of acceleration ahead/back or sideways above threshold m/s².
    Measured against what R2 felt over the last BASE_S (an average that follows slow changes), not
    with gravity taken away from the chip's angles: on this droid those and its accelerometer disagree
    by ~20°, and gravity leaked 6.6 m/s² sideways standing still (2026-12-19). Up and down does not
    count (a bump in the floor, R2 rocking on its feet). One report per knock: hold_s after one, the
    knock ringing on is not another. threshold 0 = off. `a`: acceleration in R2's axes, gravity in."""

    BASE_S = 0.5

    def __init__(self, threshold, hold_s=1.0):
        self.threshold, self.hold_s = threshold, hold_s
        self._last = None
        self._base = None
        self._t = None

    def step(self, t, a):
        """The horizontal change of acceleration when this frame is a new impact, else None."""
        if self._base is None:
            self._base, self._t = list(a[:2]), t
            return None
        dx, dy = a[0] - self._base[0], a[1] - self._base[1]
        k = min(1.0, max(0.0, t - self._t) / self.BASE_S)
        self._t = t
        h = math.hypot(dx, dy)
        new = self.threshold > 0 and h >= self.threshold and (self._last is None or t - self._last >= self.hold_s)
        self._base[0] += k * dx           # what R2 feels follows, a lasting change included
        self._base[1] += k * dy
        if not new:
            return None
        self._last = t
        return h


def _r2(v):
    return None if v is None else round(v, 2)


def status(*, connected, port, fps, bad_frames, cfg, last_frame_age, bump, simulate, error):
    """The /imu/status JSON the console reads (twice a second)."""
    return json.dumps({
        "connected": connected, "port": port, "fps": fps, "bad_frames": bad_frames,
        "levelled": cfg["level"] is not None, "level": cfg["level"], "box": cfg["box"], "front": cfg["front"],
        "in_use": cfg["in_use"], "invert_yaw": cfg["invert_yaw"], "last_frame_age": _r2(last_frame_age),
        "bump": _r2(bump), "simulate": simulate, "error": error,
    })


def sim_sample(t, index):
    """A pretend frame at time t: R2 turning slowly, tilting a little, being pushed about."""
    pitch, roll = 6.0 * math.sin(t * 0.7), 12.0 * math.sin(t * 0.45)      # the chip's: about X and about Y
    yaw = (12.0 * t + 180.0) % 360.0 - 180.0
    cp, sp = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))
    cr, sr = math.cos(math.radians(roll)), math.sin(math.radians(roll))
    still = (-G * cp * sr, G * sp, G * cp * cr)                   # gravity as felt at that tilt
    push = (1.2 * math.sin(t * 1.3), 0.8 * math.sin(t * 0.9 + 1.0), 0.3 * math.sin(t * 2.1))
    accel = tuple(still[i] + push[i] for i in range(3))
    return Sample(index=index & 0xFF, yaw=yaw, pitch=pitch, roll=roll, accel=accel)


def publish_every(rate_hz, publish_hz):
    """Publish one frame in this many (at least 1: publish_hz above rate_hz is every frame)."""
    if publish_hz <= 0:
        return 1
    return max(1, round(rate_hz / publish_hz))
