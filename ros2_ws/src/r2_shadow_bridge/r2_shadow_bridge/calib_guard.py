# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The rules that keep foot_calibrate safe. R2 weighs about 40 kg with two 150 W motors: 40 units
already move it at ~0.9 m/s, and on 2026-12-19 a run with no obstacle check hit a wall.

The calibration goes straight to the feet (ahead of the navigation, which has its own safety), so it
checks the lidar itself: forward only (the lidar does not see behind R2, nor all round for a turn),
small and short runs, a clear corridor to start, and a stop as soon as something comes near, the
lidar goes quiet or the autonomous mode goes off. Distances are from R2's centre along the corridor
the body needs (nav_core.clearance)."""

MAX_DRIVE_UNITS = 40      # Sabertooth units: ~0.9 m/s on the real droid
MAX_SECONDS = 2.0
START_CLEAR_M = 1.5       # free corridor from the centre to start (~1.2 m ahead of the feet)
STOP_CLEAR_M = 1.0        # stop when something is nearer than this (~0.7 m ahead of the feet)
AHEAD_DEG = 60            # the lidar must see from 60 deg right to 60 deg left of ahead
START_SCAN_AGE_S = 0.5
STOP_SCAN_AGE_S = 0.3


def check_request(drive, turn, seconds):
    """None when the run asked for is allowed, else why not."""
    if turn is not None:
        return "turns are not allowed: the lidar does not see all round R2 to keep a turn safe"
    if drive is None or drive <= 0:
        return "forward only: the lidar does not see behind R2"
    if drive > MAX_DRIVE_UNITS:
        return f"{drive} units: at most {MAX_DRIVE_UNITS} (R2 is 40 kg; 40 units is already ~0.9 m/s)"
    if not 0 < seconds <= MAX_SECONDS:
        return f"{seconds} s: at most {MAX_SECONDS} s per run"
    return None


def _lidar(scan_age_s, limit):
    if scan_age_s is None:
        return "no lidar scan: start the lidar first"
    if scan_age_s > limit:
        return f"the lidar has sent nothing for {scan_age_s:.1f} s"
    return None


def may_start(clear_m, scan_age_s):
    """None when R2 may start, else why not."""
    why = _lidar(scan_age_s, START_SCAN_AGE_S)
    if why:
        return why
    if clear_m < START_CLEAR_M:
        return (f"something {clear_m * 100:.0f} cm from R2's centre in its way: it needs "
                f"{START_CLEAR_M * 100:.0f} cm clear ahead to start")
    return None


def keep_going(clear_m, scan_age_s, auto_on):
    """None while the run may go on, else why it stops now."""
    if not auto_on:
        return "the autonomous mode went off"
    why = _lidar(scan_age_s, STOP_SCAN_AGE_S)
    if why:
        return why
    if clear_m < STOP_CLEAR_M:
        return f"stopped: something {clear_m * 100:.0f} cm from R2's centre ahead"
    return None


def _wrap(a):
    return (a + 180.0) % 360.0 - 180.0


def sees_ahead(lidar):
    """None when the lidar sees all of AHEAD_DEG either side of R2's ahead, else why not. A ray
    with no echo is 'clear', so a corridor the lidar cannot see would look free: never drive there.
    Same geometry as scan_crop: base angle = yaw_deg + scan angle, field of view round the scan's
    0, blind sectors in the lidar's own degrees, mirrored when it is upside down."""
    yaw, fov = lidar.get("yaw_deg", 0.0), lidar.get("fov_deg", 360.0)
    sectors = [(-b, -a) if lidar.get("inverted") else (a, b) for a, b in lidar.get("blind_sectors", [])]
    for base in range(-AHEAD_DEG, AHEAD_DEG + 1):
        a = _wrap(base - yaw)
        if fov < 360 and abs(a) > fov / 2:
            return f"the lidar's field of view does not reach {base} deg from ahead"
        for lo, hi in sectors:
            if (lo <= a <= hi) if lo <= hi else (a >= lo or a <= hi):
                return f"{base} deg from ahead is in a blind sector of the lidar"
    return None


def travelled(start, end):
    """Metres between two (x, y) of /odom_rf2o (the lidar's own odometry: it sees the room move), or
    None when one is missing. It drifts about 1 cm a second standing still: fine for a 1-2 s run."""
    if start is None or end is None:
        return None
    return ((end[0] - start[0]) ** 2 + (end[1] - start[1]) ** 2) ** 0.5
