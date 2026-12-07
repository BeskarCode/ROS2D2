# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Dome tracking control law, ported from the proof of concept (DomeTracker/poc).

No ROS here, so it can be unit-tested and tuned on its own.

Units:
  error  -1 (face at the left edge) .. 0 (centre) .. +1 (right edge)
  speed  ShadowMD DM: units, signed; 0 = stop
"""

from dataclasses import dataclass


@dataclass
class Gains:
    min_speed: int = 18      # speed just outside the dead zone
    max_speed: int = 58      # speed with the face at the edge
    kd: float = 0.3          # how much the face's own speed counts, in seconds
    deadzone: float = 0.15   # centre band with no movement, 0-1
    invert: bool = True      # turn the other way (on for the droid the PoC was tuned on)
    lost_after: float = 0.2  # no face for this long -> dome stops, seconds


class DomeTracker:
    def __init__(self, gains=None):
        self.gains = gains or Gains()
        self.reset()

    def reset(self):
        self.smooth_err = 0.0
        self.rate = 0.0          # how fast the face moves across the picture, halves per second
        self.prev_err = None
        self.prev_t = 0.0
        self.last_face_t = None

    def face(self, err, t):
        """A picture taken at time t had the face at err."""
        self.smooth_err = 0.5 * self.smooth_err + 0.5 * err      # calm the jitter between frames
        if self.prev_err is not None and 0 < t - self.prev_t < 0.2:
            self.rate = 0.6 * self.rate + 0.4 * (err - self.prev_err) / (t - self.prev_t)
        self.prev_err, self.prev_t = err, t
        self.last_face_t = t

    def no_face(self):
        """A picture without a face."""
        self.smooth_err = 0.0
        self.rate = 0.0
        self.prev_err = None

    def has_target(self, now):
        return self.last_face_t is not None and now - self.last_face_t <= self.gains.lost_after

    def speed(self, now):
        """DM: speed for this moment."""
        g = self.gains
        if not self.has_target(now):
            return 0
        # Where the face is plus where it is heading: moving out speeds the dome up,
        # coming back to the centre (the dome catching up) brakes it before it overshoots.
        u = self.smooth_err + g.kd * self.rate
        if abs(u) < g.deadzone or (u > 0) != (self.smooth_err > 0):
            return 0
        frac = min((abs(u) - g.deadzone) / (1 - g.deadzone), 1.0)
        mag = g.min_speed + (g.max_speed - g.min_speed) * frac
        return int(round(mag)) * (1 if u > 0 else -1) * (-1 if g.invert else 1)


def face_error(center_x, width):
    """Pixel column of the face centre -> -1 .. +1."""
    return (center_x - width / 2) / (width / 2)


SPEED_REF = 80   # ShadowMDLite's DOME_TRACKER_MAX_SPEED: deg_per_s_at_80 is measured here


class DomeEstimate:
    """Dome angle worked out from the speeds sent (the dome has no position sensor).

    Degrees, + = turned right (towards a face with a positive error), wrapped to -180..180.
    """

    def __init__(self, deg_per_s_at_80=90.0):
        self.deg_per_s_at_80 = deg_per_s_at_80
        self.reset()

    def reset(self):
        self.angle = 0.0

    def update(self, speed, invert, dt):
        # The tracker flips the sign with invert, so flip it back to get the real direction
        direction = -1 if invert else 1
        self.angle += direction * speed / SPEED_REF * self.deg_per_s_at_80 * dt
        self.angle = (self.angle + 180.0) % 360.0 - 180.0


MEGA_TIMEOUT = 0.3   # s: the Mega stops the dome this long after the last ROS:DOME: order


class SpeedIntegrator:
    """The dome angle from every DM: speed ordered on /dome/speed_cmd, whoever sent it (face tracking,
    Follow a colour, Patrol / Free roam). An order counts until the next one, or MEGA_TIMEOUT."""

    def __init__(self, deg_per_s_at_80=90.0):
        self.est = DomeEstimate(deg_per_s_at_80)
        self.reset()

    def reset(self):
        self.est.reset()
        self.last = None             # (t, speed, invert) of the last order, counted up to `counted`
        self.counted = None

    def _catch_up(self, now):
        if self.last is None:
            return
        t, speed, invert = self.last
        end = min(now, t + MEGA_TIMEOUT)
        if end > self.counted:
            self.est.update(speed, invert, end - self.counted)
            self.counted = end

    def on_speed(self, t, speed, invert):
        self._catch_up(t)
        self.last, self.counted = (t, speed, invert), t

    def angle(self, now):
        self._catch_up(now)
        return self.est.angle


REF_HALF_FOV = 30.0   # degrees off centre that count as error 1 (the gains were tuned on a 60 deg camera)


def bearing_deg(err, yaw_deg, hfov_deg):
    """Face error in one camera's picture -> degrees from the dome's front (+ = right)."""
    return yaw_deg + err * hfov_deg / 2


def in_view(rel_deg, cameras):
    """Whether a direction (degrees from the dome's front) falls in any camera's view.

    cameras: iterable of (yaw_deg, hfov_deg).
    """
    return any(_angle_diff(rel_deg, yaw) <= hfov / 2 for yaw, hfov in cameras)     # a rear camera at 180 sees -179 too


def pick_face(latest, now, max_age):
    """The face to follow among several cameras: the biggest one seen recently.

    latest: {camera: (t, bearing_deg, size)} with the newest face of each camera, size as a
    fraction of the picture width (so cameras with different resolutions compare fairly).
    Returns (t, bearing_deg) or None.
    """
    fresh = [v for v in latest.values() if v is not None and now - v[0] <= max_age]
    if not fresh:
        return None
    t, bearing, _ = max(fresh, key=lambda v: v[2])
    return t, bearing


def _wrap_deg(a):
    """An angle in degrees brought to -180..180."""
    return (a + 180.0) % 360.0 - 180.0


def _angle_diff(a, b):
    """How far apart two bearings are in degrees, the short way round (178 and -179 are 3 apart)."""
    return abs((a - b + 180.0) % 360.0 - 180.0)


class FaceLock:
    """Which face to follow when there are several: calmly, not the biggest of every picture.

    It keeps the face it has while that one stays within gate_deg of where it last was (people
    move, a bigger face coming in does not steal the dome). Lost, it waits calm_s with the dome
    still: the same face coming back is the same face. After that, the biggest face in view is
    the new one (new_lock: the time to say hello).

    faces: [(t, bearing_deg, size, ...)] seen recently, bearing in a frame that does not turn with
    the dome (so the dome's own turning does not look like the face moving). Extra items are kept.
    update() -> (face or None, new_lock, waiting).
    """

    def __init__(self, gate_deg=15.0, calm_s=2.0):
        self.gate_deg = gate_deg
        self.calm_s = calm_s
        self.reset()

    def reset(self):
        self.bearing = None       # where the face it follows was last seen
        self.last_seen = None

    def update(self, faces, now):
        if self.bearing is not None:
            near = [f for f in faces if _angle_diff(f[1], self.bearing) <= self.gate_deg]
            if near:
                f = min(near, key=lambda f: _angle_diff(f[1], self.bearing))
                self.bearing, self.last_seen = f[1], now
                return f, False, False
            if now - self.last_seen <= self.calm_s:
                return None, False, True          # lost it a moment ago: wait, the dome still
            self.reset()
        if not faces:
            return None, False, False
        f = max(faces, key=lambda f: f[2])
        self.bearing, self.last_seen = f[1], now
        return f, True, False


class SoundGate:
    """Not the same sound twice within min_gap_s (two people taking turns in front of R2)."""

    def __init__(self, min_gap_s=3.0):
        self.min_gap_s = min_gap_s
        self.last = None

    def ready(self, now):
        if self.last is not None and now - self.last < self.min_gap_s:
            return False
        self.last = now
        return True


def face_to_error(bearing, dome_deg, cameras, simulate):
    """Bearing of a face (degrees, from where the cameras point now) -> tracker error.

    With simulate the cameras stay still but pretend to turn with the (estimated) dome:
    the face is shifted by the dome angle and dropped if no camera would see it any more.
    """
    # wrapped to -180..180: a face at +179 with the dome at -179 is 2 degrees off, not 358
    rel = _wrap_deg(bearing - dome_deg) if simulate else bearing
    if simulate and not in_view(rel, cameras):
        return None
    return rel / REF_HALF_FOV


STATUS_EVERY = 1.0   # s: the status is resent this often while it stays the same


def status_due(text, now, last_text, last_at, every=STATUS_EVERY):
    """Send the tracker's status? When it changes, else once every `every` seconds."""
    return text != last_text or now - last_at >= every
