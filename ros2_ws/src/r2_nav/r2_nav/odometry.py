# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Odometry without wheel encoders (dead reckoning), without ROS.

Where R2 is, worked out from what really went to the Mega: each ROS:FOOT:<drive>,<turn> line on
/mega/tx (the bridge's own copy of what it wrote), turned into m/s and rad/s with the bridge's
calibration (foot_calibrate), held for FOOT_LASTS like the Mega's own watchdog. The heading comes
from the IMU (/imu/data, Madgwick, no magnetometer) when it is fresh: much better than the
commanded turn on a floor where the feet slip.

With a laser odometry (rf2o_laser_odometry on /scan -> /odom_rf2o) the movement comes from what the
lidar sees go by instead of from the commands, so the feet's slips do not add up; its heading is
used when there is no IMU. When it goes silent the commands take over again.
"""
import math
import re

FOOT = re.compile(r"^ROS:FOOT:(-?\d+),(-?\d+)$")
FOOT_LASTS = 0.3          # s: the Mega stops the feet after this without a new command
IMU_STALE = 0.5           # s: an older IMU heading is not used
LASER_STALE = 0.3         # s: an older laser odometry is not used (rf2o runs at the lidar's 10 Hz)
# A laser odometry step is not believed when it jumps further than R2 can go (a reflection, someone
# walking past the lidar) or turns the other way to the IMU; then the commands are used for that step
LASER_JUMP_K = 2.0        # at most this many times the commanded speed...
LASER_MAX_IDLE_MPS = 0.8  # ...or this, with no command: driving by hand reached 0.77 m/s (2026-12-29), and 0.5 lost 40 % of the way
LASER_TURN_MIN = 0.03     # rad: smaller turns are noise, their sign means nothing
# The loop runs at 20 Hz and rf2o at 10: the speed comes from the time between laser odometries, not from
# the loop's. Over this many of them: they arrive some ms early or late, and one alone would jump with that
LASER_SPEED_STEPS = 2
# How good /odom is: "scan_matched" while rf2o's steps are used, else "commands_only" (from what was
# sent to the feet: R2 pushing something it cannot see still "moves")
QUALITIES = ("scan_matched", "commands_only")


def parse_foot(line):
    """(drive, turn) units from a ROS:FOOT: line, else None."""
    m = FOOT.match(line.strip())
    return (int(m.group(1)), int(m.group(2))) if m else None


def yaw_of(qx, qy, qz, qw):
    return math.atan2(2 * (qw * qz + qx * qy), 1 - 2 * (qy * qy + qz * qz))


def wrap(a):
    return math.atan2(math.sin(a), math.cos(a))


def laser_step_ok(step, cmd_v, dt, imu_turn):
    """False for a laser odometry step (ahead, left, turned) that jumps or turns against the IMU,
    or that is not a number (NaN / inf: it passed every comparison below and left the dead
    reckoning NaN for good, 2026-12-19 review)."""
    if not all(math.isfinite(v) for v in step):
        return False
    if math.hypot(step[0], step[1]) > max(LASER_JUMP_K * abs(cmd_v), LASER_MAX_IDLE_MPS) * dt + 0.005:
        return False
    if (imu_turn is not None and abs(step[2]) > LASER_TURN_MIN and abs(imu_turn) > LASER_TURN_MIN
            and (step[2] > 0) != (imu_turn > 0)):
        return False
    return True


class SlipDetector:
    """The feet are told to turn but the IMU does not see R2 turn: they slip, or it is stuck."""

    def __init__(self, hold_s=1.0, min_w=0.15, ratio=0.25):
        self.hold_s, self.min_w, self.ratio = hold_s, min_w, ratio
        self.since = None

    def update(self, now, cmd_w, imu_w):
        if imu_w is None or abs(cmd_w) < self.min_w or abs(imu_w) >= self.ratio * abs(cmd_w):
            self.since = None
            return False
        if self.since is None:
            self.since = now
        return now - self.since >= self.hold_s


class DeadReckoning:
    def __init__(self, drive_per_mps=50.0, turn_per_radps=30.0):
        self.drive_per_mps, self.turn_per_radps = drive_per_mps, turn_per_radps
        self.x = self.y = self.th = 0.0
        self.v = self.w = 0.0
        self.foot = None          # (time, drive, turn)
        self.imu = None           # (time, yaw)
        self.imu_offset = None    # odom heading = IMU yaw + offset (set the first time the IMU is used)
        self.laser = None         # (time, x, y, th) of the laser odometry, in its own frame
        self.laser_prev = None    # the (time, x, y, th) of the last one used
        self.laser_steps = []     # [(seconds, ahead, turned)] of the last LASER_SPEED_STEPS, for the speed
        self.last = None
        self.laser_used = False   # the last step's movement came from the laser odometry
        self.laser_rejected = 0   # laser steps not believed so far (laser_step_ok)

    @property
    def quality(self):
        return QUALITIES[0] if self.laser_used else QUALITIES[1]

    def on_foot(self, now, drive, turn):
        self.foot = (now, drive, turn)

    def on_imu(self, now, yaw):
        self.imu = (now, yaw)

    def on_laser(self, now, x, y, th):
        self.laser = (now, x, y, th)

    def step(self, now):
        """Integrate up to `now`; returns (x, y, th, v, w). Between two laser odometries R2 is where the
        last one left it, at the speed it measured."""
        if self.last is None:
            self.last = now
            return self.x, self.y, self.th, 0.0, 0.0
        dt = tick = max(0.0, min(0.5, now - self.last))
        self.last = now
        v = w = 0.0
        if self.foot and now - self.foot[0] < FOOT_LASTS:
            v, w = self.foot[1] / self.drive_per_mps, self.foot[2] / self.turn_per_radps
        th0 = self.th
        # the laser odometry's step since our previous one, in R2's own frame (ahead, left, turned)
        laser_step, new = None, False
        if self.laser and now - self.laser[0] < LASER_STALE:
            t, lx, ly, lth = self.laser
            if self.laser_prev is not None:
                pt, px, py, pth = self.laser_prev
                c, s = math.cos(-pth), math.sin(-pth)
                laser_step = ((lx - px) * c - (ly - py) * s, (lx - px) * s + (ly - py) * c, wrap(lth - pth))
                new = t > pt
                if new:
                    dt = max(dt, min(0.5, t - pt))    # what this step took: since the last laser odometry
            self.laser_prev = (t, lx, ly, lth)
        else:
            self.laser_prev, self.laser_steps = None, []      # back later: start from there, no jump
        imu_fresh = self.imu and now - self.imu[0] < IMU_STALE
        if imu_fresh and self.imu_offset is None:
            self.imu_offset = wrap(self.th - self.imu[1])
        imu_turn = wrap(self.imu[1] + self.imu_offset - th0) if imu_fresh else None
        if laser_step is not None and not laser_step_ok(laser_step, v, dt, imu_turn):
            laser_step = None                         # the commands drive this step (laser_prev moved on)
            self.laser_steps = []
            self.laser_rejected += 1
        elif new:
            self.laser_steps = (self.laser_steps + [(dt, laser_step[0], laser_step[2])])[-LASER_SPEED_STEPS:]
        took = sum(k[0] for k in self.laser_steps)
        self.laser_used = laser_step is not None
        if imu_fresh:
            th1 = wrap(self.imu[1] + self.imu_offset)
            if tick > 0:
                w = wrap(th1 - th0) / tick            # what it really turned
        else:
            self.imu_offset = None                    # back on the IMU later: start from where we are
            if laser_step is not None:
                th1 = wrap(th0 + laser_step[2])
                w = sum(k[2] for k in self.laser_steps) / took if took > 0 else 0.0
            else:
                th1 = wrap(th0 + w * dt)
        mid = th0 + wrap(th1 - th0) / 2
        if laser_step is not None:
            ahead, left = laser_step[0], laser_step[1]
            v = sum(k[1] for k in self.laser_steps) / took if took > 0 else 0.0
        else:
            ahead, left = v * dt, 0.0
        self.x += ahead * math.cos(mid) - left * math.sin(mid)
        self.y += ahead * math.sin(mid) + left * math.cos(mid)
        self.th, self.v, self.w = th1, v, w
        return self.x, self.y, self.th, v, w
