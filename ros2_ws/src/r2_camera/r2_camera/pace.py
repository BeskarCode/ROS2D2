# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""At most `fps` pictures a second out of the camera node, whatever the camera gives.

A webcam asked for 15 fps often sends 30 anyway (or the network camera picks its own pace).
The limit goes here, in the camera, and not as a max_rate_hz in each detector: a picture
skipped here is never encoded, sent nor decoded by anyone, and every listener (face detector,
colour marker, the console's stream) gets the same pictures. The camera is still read at its
own pace, so the next picture published is always the newest one.

Jitter-tolerant: a picture up to a quarter of a period early still counts, so a 15 fps camera
that wobbles keeps all its pictures; after a stall it starts again from now, with no burst.
"""


class FramePacer:
    def __init__(self, fps: float, slack: float = 0.25):
        self._period = 1.0 / fps if fps > 0 else 0.0
        self._tol = slack * self._period
        self._next = None

    def due(self, now: float) -> bool:
        """True if the picture read at `now` (seconds, monotonic) should be published."""
        if not self._period:
            return True
        if self._next is None:
            self._next = now + self._period
            return True
        if now >= self._next - self._tol:
            # more than a period late (a stall): start again from now, no catching up in a burst
            self._next = now + self._period if now - self._next > self._period else self._next + self._period
            return True
        return False
