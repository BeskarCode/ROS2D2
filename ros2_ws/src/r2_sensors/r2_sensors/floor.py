# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The floor rule, one for every mode (navigator, follow), the simulator and the console (mirrored in
r2_web/www/sensormath.js, both run test/floor_cases.json).

A floor sensor looks down at the floor: on a flat floor it reads floor_normal (calibrated from the
console, else computed from where it sits). Something low in the way cuts the beam short; a step down
or a hole makes it read longer, or nothing. The margins are cm of height (step_cm, obstacle_cm,
default 3), turned into reading with the sensor's angle: a height h is h / sin(pitch) of reading.
A calibration only counts while the sensor is where it was calibrated (floor_at: z and pitch)."""
import math

MARGIN_CM = 3.0          # default step_cm / obstacle_cm
AT_Z = 0.005             # m and deg: a calibration made this close to where the sensor is now still counts
AT_PITCH = 0.5


def is_floor(s):
    """A floor sensor: its mode says so; without one, tilted down more than 30 deg (as always)."""
    if "mode" in s:
        return s["mode"] == "floor"
    return s.get("pitch_deg", 0) > 30


def computed_floor(s):
    """What it reads on a flat floor, from where it sits (z, pitch_deg)."""
    return s["z"] / math.sin(math.radians(s["pitch_deg"]))


def calibrated(s):
    """It has a floor_normal made where it is now."""
    at = s.get("floor_at")
    return (s.get("floor_normal") is not None and isinstance(at, dict)
            and abs(at.get("z", math.inf) - s["z"]) <= AT_Z and abs(at.get("pitch_deg", math.inf) - s["pitch_deg"]) <= AT_PITCH)


def floor_normal(s):
    return s["floor_normal"] if calibrated(s) else computed_floor(s)


def floor_limits(s):
    """(low, high): the readings between which the floor is normal."""
    k = math.sin(math.radians(s["pitch_deg"]))
    n = floor_normal(s)
    return (n - s.get("obstacle_cm", MARGIN_CM) / 100 / k, n + s.get("step_cm", MARGIN_CM) / 100 / k)


def floor_problem(s, d):
    """'something low' / 'no floor' / None for a reading d (None = no echo = no floor)."""
    lo, hi = floor_limits(s)
    if d is None or d > hi:
        return "no floor"
    return "something low" if d < lo else None
