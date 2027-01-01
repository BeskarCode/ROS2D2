# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Text protocol of ShadowMD's USB serial port (115200 baud, one command per line).

Everything ROS sends starts with ROS:, so it stands apart from the console commands:

  ROS:FOOT:<drive>,<turn>  feet, Sabertooth units -127..127 each (the Mega clamps them to
                           its own limits). Only in autonomous mode; silent on success.
                           The Mega stops the feet if none arrives for 300 ms.
  ROS:AUTO:0               switch the autonomous mode off. Only the controller (PS + L2)
                           can switch it on.
  ROS:AUTO:?               ask for the state
  ROS:DOME:<speed>         dome speed, -127..127 (the firmware clamps it). Silent on success.
                           Only with face tracking on; stops after 300 ms without one, and the
                           dome stick always wins. DM:<speed> is the same (DomeTracker PoC).
  ROS:TRACK:0              switch face tracking off. Only the controller (PS + L2 on the dome
                           Nav) can switch it on. It has nothing to do with the autonomous mode.
  ROS:TRACK:?              ask for the state

  ROS:BIND:CLEAR          forget the combo bindings (answers "BIND CLEAR")
  ROS:BIND:<COMBO>,<mode> bind a controller combo to a mode (goto|forward|patrol|follow|free|come|gestures|explore;
                           none frees it);
                           answers "BIND OK <COMBO> <mode>". ROS:BIND:RESET restores the default
                           (FOOT_PS_L2 -> goto). Errors: ERR BIND FULL, ERR unknown combo/mode.

The Mega answers state changes with "AUTO ON <mode>" (plain "AUTO ON" on old firmware) or "AUTO OFF <reason>"
(reason: boot, button, stick, controller, pi), and "TRACK ON" or "TRACK OFF <reason>"
(reason: boot, button, controller, pi).

Console commands the bridge lets through from /mega/command:
  MD:<n>          MarcDuino function n, like a controller button (answers "OK ...")
  S1:<cmd>        raw command to the MarcDuino on Serial1 (dome), e.g. S1::SE01
  S3:<cmd>        raw command to Serial3 (body)
Errors come back as lines starting with "ERR".
"""

import math
import re

DOME_STOP ="ROS:DOME:0\n"
FOOT_STOP = "ROS:FOOT:0,0\n"


def _clamp(value, limit):
    return max(-limit, min(limit, value))


def dome_line(speed, max_speed):
    """ROS:DOME: line for a speed, clamped to +-max_speed."""
    return f"ROS:DOME:{_clamp(int(speed), max_speed)}\n"


def dome_allowed(track_on, auto_on):
    """Does the Mega take ROS:DOME: now? With face tracking on or the autonomous mode on (the
    firmware's domeTrackerActive): Patrol, Free roam and Follow a colour turn the dome too."""
    return bool(track_on) or bool(auto_on)


def dome_tick(fresh, speed, stopped, max_speed):
    """What to send to the Mega on one bridge tick: (line or None, stopped).

    While the dome turns, repeat ROS:DOME: so the Mega's 300 ms timeout never fires.
    When it should stand still (speed 0, or the dome command went stale), send a single
    stop and then nothing: the dome is already stopped and the controller stays free.
    """
    line = dome_line(speed, max_speed)
    if fresh and line != DOME_STOP:
        return line, False
    if not stopped:
        return DOME_STOP, True
    return None, True


def foot_line(drive, turn):
    return f"ROS:FOOT:{int(drive)},{int(turn)}\n"


def twist_to_units(linear, angular, drive_per_mps, turn_per_radps, max_linear, max_angular):
    """m/s and rad/s -> Sabertooth (drive, turn), limited to max_linear/max_angular first.

    NaN or infinity (a planner bug upstream) means stop, never full speed.
    """
    if not (math.isfinite(linear) and math.isfinite(angular)):
        return 0, 0
    drive = round(_clamp(linear, max_linear) * drive_per_mps)
    turn = round(_clamp(angular, max_angular) * turn_per_radps)
    return _clamp(int(drive), 127), _clamp(int(turn), 127)


CREEP_FROM = 0.04          # m/s: slower than this the lidar's odometry says nothing
CREEP_GAIN = 60.0          # units per m/s


def creep_hold(want, w_want, measured, max_units):
    """Drive units (never forward) against R2 going forward while it only has to turn: one foot holds more than the
    other and it turns round it, 0.13 m/s (2026-12-31: 80 cm in 10 s, in between two things). 0 when it does not
    creep, so it never drives backwards by itself. max_units 0 = off."""
    if want or not w_want or measured is None or measured <= CREEP_FROM:
        return 0
    return -int(round(min(max_units, CREEP_GAIN * (measured - CREEP_FROM))))


ROLL_TURN_FROM, ROLL_TURN_ALL = 0.04, 0.12     # m/s
TURN_PUSHES = 12           # units of turn that make a foot slip and R2 creep the other way


def turn_ceiling(want, measured, max_units, v_min):
    """The most turn units while R2 has to drive as well: none until it rolls, and all of them from ROLL_TURN_ALL.
    One foot pushing against the other holds R2 where it is: standing and pushing over 24 units of turn it set off
    2 times of 64, straight on 16 of 44 each half second (2027-01-01; the day before, 18 of 172 and 32 of 96). And
    rolling slowly in a curve more and more turn stopped it. Turning on the spot (no drive asked) is as it was."""
    if abs(want) < v_min / 2:
        return float(max_units)
    going = math.copysign(1, want) * (measured or 0.0)
    return max_units * min(1.0, max(0.0, (going - ROLL_TURN_FROM) / (ROLL_TURN_ALL - ROLL_TURN_FROM)))


class SpeedLoop:
    """The feet's drive from the speed the lidar measures (rf2o), as a thumb on the stick: R2 has no
    wheel encoders and the Sabertooth's units are power, not speed (2026-12-19: 20 units ran up to
    0.47 m/s on the hard floor, 12 only hummed on carpet). Still: up up_per_s a second until it moves.
    The moment it moves it eases to ease of that (getting a 40 kg droid going takes more than keeping
    it going; the lidar sees it late). Moving: up slowly while too slow, down fast while too fast. Asked below min_speed
    (slower than R2 goes steadily, ~0.2 once it breaks away) is standing: it lunged and stopped by turns
    otherwise (2026-12-19). It steers by where the speed is going (lead_s ahead at the speed-up it sees): the droid
    kept speeding up at 23 units to 0.46 while the lidar, late, still said too slow. Never above max_units; at max_units
    and still not moving for stuck_s: stuck, 0 until the navigation asks a stop. 0 asked = 0 at once.
    After a short stop (under restart_s) the same way it starts at restart of the least power that broke it
    away the last times, or near what it already pushed without moving, not at 0: the floor's resistance is
    learned across the stops (2026-12-28: one-scan stops cost 1-2 s standing each). restart 0 = off.
    push > 0: rolling, the power is what keeps it rolling (roll, learned: a part of the break-away first,
    then corrected slowly) plus push units per m/s still missing. R2 gathers speed like a mass and the lidar
    sees it ~0.45 s late: adding to the power while too slow and taking it off while too fast swung between
    6 and 16 units, standing still every 2-3 s (2026-12-28). push 0 = that older way.
    jam_s > 0: near max_units for jam_s and, on average, not moving: jammed or slipping. It rests rest_s and
    tries again from low and slower, jam_tries times, then stuck. The average, not each reading: the shaking of
    a slipping foot looks like turning now and then (2026-12-29: 8 s pushing at 40 units on a change of floor).
    calm_s: standing, it moves when the mean of the last calm_s says so.
    start: the units a first start begins at (well below what moves R2 on any floor seen).
    climb > 0: rolling, over gentle_from it adds at most this many units a second (0 = twice up_per_s). A foot that
    begins to slip turns R2 less, and the loop answered with 8 -> 40 units in 0.9 s: it slipped more (2026-12-31).
    asked and measured in m/s along R2's front (negative = backwards); returns the drive units.
    step's ceiling: no more than this now (turn_ceiling); held under it R2 is not jammed."""

    ROLL = 0.6                     # of the break-away: what keeps it rolling, until it learns it
    GENTLE_FROM, GENTLE = 9.0, 0.6  # units; of up_per_s: what is added before the lidar sees it roll is a lunge
    BRAKE, BRAKE_FROM = 4.0, 0.06  # times push, for what is over this many m/s too fast: asked 0.08 it rolled
                                   # on at 0.17-0.26 (2026-12-28); nearer, gently, or it stalls
    ROLL_LEARN = 12.0              # units/s per m/s of error: how fast roll is corrected
    MOVING = 0.03                  # m/s: below this R2 is standing (rf2o drifts ~0.01 still)
    TRIED = 0.8                    # of the power that did not move it: where it goes on after a short stop
    WRONG_FROM = 8.0               # units: with less, what moves R2 the other way is not this push
    JAM = 0.85                     # of max_units: pushing that hard without moving is a jam (a shake eases it a bit)
    JAM_SLOWER = 0.7               # each try after a jam adds power this much slower
    JAM_FORGET_S = 20.0            # a jam this long ago does not count any more
    STOOD_S = 0.3                  # s standing while pushed before moving counts as a break-away (not still rolling)

    def __init__(self, max_units=35, up_per_s=12.0, gain_up=40.0, gain_down=200.0, ease=0.85, stuck_s=3.0,
                 min_speed=0.12, moving=0.03, wrong_s=0.5, lead_s=0.5, hold=0.4, down_per_s=20.0,
                 restart=0.0, restart_s=3.0, push=0.0, start=0.0, gentle_from=GENTLE_FROM, roll=ROLL,
                 brake_from=BRAKE_FROM, jam_s=0.0, rest_s=0.8, jam_tries=3, calm_s=0.0, climb=0.0):
        self.max_units, self.up_per_s, self.ease, self.min_speed = max_units, up_per_s, ease, min_speed
        self.MOVING, self.wrong_s = moving, wrong_s
        self.wrong_at, self.wrong_way = None, False
        self.gain_up, self.gain_down, self.stuck_s = gain_up, gain_down, stuck_s
        self.u, self.t, self.sign, self.at_max = 0.0, None, 0, None
        self.stuck = self.moving = False
        self.lead_s, self.prev, self.accel = lead_s, None, 0.0
        self.hold_f, self.down_per_s, self.hold = hold, down_per_s, 0.0
        self.restart, self.restart_s = restart, restart_s
        self.breaks, self.break_sign, self.tried, self.drove_at = [], 0, 0.0, None
        self.push, self.roll = push, None
        self.start, self.gentle_from, self.roll_part, self.brake_from = start, gentle_from, roll, brake_from
        self.jam_s, self.rest_s, self.jam_tries = jam_s, rest_s, jam_tries
        self.calm_s, self.climb = calm_s, climb
        self.recent, self.jams, self.jam_at, self.rest_until = [], 0, None, None
        self.calm = []                 # the last readings while standing (calm_s)

    def reset(self):
        """Stopped, and nothing remembered: the next start is from 0."""
        self._stop()
        self.breaks, self.break_sign, self.tried, self.drove_at = [], 0, 0.0, None
        self.roll = None
        self.jams, self.jam_at, self.rest_until = 0, None, None

    def resting(self, t):
        return self.rest_until is not None and t < self.rest_until

    def rest(self, t, until):
        """Nothing until then (this loop jammed, or the other one did: a foot slips with both), then from low."""
        self._stop()
        self.rest_until, self.tried, self.drove_at = until, 0.0, None

    def _jammed(self, t, v):
        """Near the ceiling for jam_s and on average not moving."""
        self.recent = [x for x in self.recent if x[0] > t - self.jam_s - 1e-9] + [(t, self.u, v)]
        if t - self.recent[0][0] < 0.9 * self.jam_s:
            return False
        if sum(x[2] for x in self.recent) / len(self.recent) >= self.MOVING:
            self.jams = 0                              # it really moves: out of the jam
            return False
        return min(x[1] for x in self.recent) >= self.JAM * self.max_units

    def _stop(self):
        self.recent, self.calm = [], []
        self.stood_at = None
        self.u, self.sign, self.at_max, self.stuck, self.moving = 0.0, 0, None, False, False
        self.prev, self.accel, self.hold = None, 0.0, 0.0
        self.wrong_at, self.wrong_way = None, False

    def step(self, t, asked, measured, turning=False, ceiling=None):
        dt = 0.0 if self.t is None else min(0.5, max(0.0, t - self.t))
        self.t = t
        if abs(asked) < self.min_speed / 2:
            asked = 0.0                                # much slower than R2 can go: standing, not lunging
        elif abs(asked) < self.min_speed:
            asked = math.copysign(self.min_speed, asked)   # a bit slower: the least it goes (standing, the
                                                           # navigation waited forever thinking it crept on)
        sign = (asked > 0) - (asked < 0)
        if self.resting(t):
            return 0
        self.rest_until = None
        if self.jams and not self.stuck and t - self.jam_at > self.JAM_FORGET_S:
            self.jams = 0
        if sign == 0 or sign != self.sign:
            if self.sign and self._stood(self.drove_at):     # how hard it pushed without moving R2 (a floor that
                self.tried = self.sign * self.u              # needs more): it goes on from near there
            self._stop()
            self.sign = sign
            if sign == 0:
                return 0
            self.u = self._restart_units(t, sign, measured * sign)
        if self.stuck or self.wrong_way:
            return 0
        self.drove_at = t
        want, v = abs(asked), measured * sign          # both along the way it is asked to go
        if self.calm_s and not self.moving:            # standing: a shake is not a break-away
            self.calm = [x for x in self.calm if x[0] > t - self.calm_s - 1e-9] + [(t, v)]
            v = sum(x[1] for x in self.calm) / len(self.calm)
        self.prev = (self.prev or []) + [(t, v)]           # how fast it is speeding up, over ~0.4 s (rf2o jitters)
        while len(self.prev) > 2 and self.prev[1][0] <= t - 0.4:
            self.prev.pop(0)
        t0, v0 = self.prev[0]
        self.accel = (v - v0) / (t - t0) if t - t0 >= 0.2 else 0.0
        ahead = v + self.accel * self.lead_s if v >= self.MOVING else v   # where it is going, not where it was
        if v <= -self.MOVING and not turning and (not self.push or self.u >= self.WRONG_FROM):
            # going the other way: a sign wrong round, never push on. Not while R2 turns: with a foot slipping it
            # rolls back up to 0.16 m/s as it turns (2026-12-29: 4 of 7 runs ended by this at 5 units)
            self.wrong_at = t if self.wrong_at is None else self.wrong_at
            if t - self.wrong_at >= self.wrong_s:
                self.wrong_way, self.u = True, 0.0
                return 0
        else:
            self.wrong_at = None
        if self.jam_s and self._jammed(t, v):
            self.jams, self.jam_at = self.jams + 1, t
            self.rest(t, t + self.rest_s)
            self.stuck = self.jams >= self.jam_tries
            return 0
        if v >= self.MOVING and not self.moving:
            if self._stood(t):
                if sign != self.break_sign:
                    self.breaks, self.break_sign, self.roll = [], sign, None
                self.breaks = (self.breaks + [self.u])[-3:]
            self.hold = self.u * self.hold_f                   # moving, it never needs less than this
            self.stood_at, self.tried = None, 0.0
            if self.push:                                      # one hard start (a bump) is not the floor's friction
                need = self.roll_part * (min(self.breaks) if self.breaks else self.u)
                self.roll = need if self.roll is None else min(max(self.roll, 0.75 * need), 1.4 * need)
                self.hold = min(self.hold, self.roll)
            self.moving, self.u = True, self.u * self.ease     # it broke away: ease off, as a thumb does
        elif v < self.MOVING:
            self.stood_at = t if self.stood_at is None else self.stood_at
            if self.push and self.moving and self.breaks:      # it stalled: go on from near what moves it
                self.u = max(self.u, min(self.breaks) * self.restart)
            self.moving, self.hold = False, 0.0                # standing again: the next break-away eases too
        if v < self.MOVING:
            up = self.up_per_s                         # standing: push a little more, like a thumb; with push,
            if self.push and self.u >= self.gentle_from:   # gently where R2 may already be starting to roll
                up *= self.GENTLE
            du = up * self.JAM_SLOWER ** self.jams * dt
        elif self.push:
            self.roll = min(max(0.0, self.roll + self.ROLL_LEARN * (want - v) * dt), float(self.max_units))
            err = want - ahead
            err += (self.BRAKE - 1) * min(0.0, err + self.brake_from)
            up = self.climb if self.climb and self.u >= self.gentle_from else 2 * self.up_per_s
            du = min(self.roll + self.push * err - self.u, up * dt)
        elif ahead < want:
            du = min(self.up_per_s * dt, self.gain_up * (want - ahead) * dt)
        else:
            du = -self.gain_down * (ahead - want) * dt     # too fast (or soon): ease off, quicker than it went up
            du = max(du, -self.down_per_s * dt)            # but gently: the Sabertooth brakes, R2 stopped dead

        floor = self.hold if self.moving else 0.0          # moving: never below hold of the break-away (it
        self.u = min(float(self.max_units), max(floor, self.u + du))   # stopped dead and lunged again)
        if ceiling is not None and self.u > ceiling:
            self.u = min(self.u, max(ceiling, self.start))     # ready to go on from start once it may
            self.at_max = None
            return int(round(sign * min(self.u, ceiling)))
        if self.u >= self.max_units and v < self.MOVING:
            self.at_max = t if self.at_max is None else self.at_max
            if t - self.at_max >= self.stuck_s:
                self.stuck, self.u = True, 0.0
                return 0
        else:
            self.at_max = None
        return int(round(sign * self.u))

    def _stood(self, t):
        return self.stood_at is not None and t is not None and t - self.stood_at >= self.STOOD_S - 1e-9

    def _restart_units(self, t, sign, v):
        """The power to start again with after a stop: 0 unless it drove less than restart_s ago.
        From the least of the last break-aways this way: one hard start (28 units over a bump, 15 the others)
        must not make the next one a lunge; or near what it already pushed without moving, if that is more.
        Still rolling, only what keeps it going (hold)."""
        if not self.restart or self.drove_at is None or t - self.drove_at > self.restart_s:
            return self.start if v < self.MOVING else 0.0
        broke = min(self.breaks) if self.breaks and sign == self.break_sign else 0.0
        if v >= self.MOVING:
            return broke * self.hold_f
        return max(self.start, broke * self.restart, self.tried * sign * self.TRIED)


def turn_ask(v, w, v_min, w_min, w_min_driving):
    """The turn the turn loop is asked (rad/s). In place (|v| < v_min/2, where SpeedLoop leaves the
    feet still): at least w_min, the least R2 turns steadily from standing (2026-12-19 by hand:
    0.5-1.3 rad/s; asked 0.15 it hardly moved). Driving it turns easily: below w_min_driving none,
    else as asked. Asked between v_min/2 and v_min SpeedLoop rolls at v_min, so that is driving
    too: before, a small correction there became a 0.5 rad/s swing (review 2026-12-19)."""
    if w == 0:
        return 0.0
    if abs(v) < v_min / 2:
        return w if abs(w) >= w_min else math.copysign(w_min, w)
    return w if abs(w) >= w_min_driving else 0.0


class SpeedWatch:
    """R2 going faster than asked, measured by the lidar (rf2o: how the still things round it come
    closer): a runaway, stop. 2026-12-19 R2 went up to 0.47 m/s while the navigation asked 0.05-0.16:
    the Sabertooth's units are power, not speed, and 40 kg on a hard floor keeps speeding up.
    Speed over window_s of poses; a runaway only if it lasts hold_s (one scan matched off, or a
    crowd walking past, is not). Fooled the other way it says nothing: the safety circle still stops."""

    def __init__(self, margin=0.15, window_s=0.5, hold_s=0.3):
        self.margin, self.window_s, self.hold_s = margin, window_s, hold_s
        self.poses = []
        self.since = None

    def pose(self, t, x, y, yaw=0.0):
        self.poses.append((t, x, y, yaw))
        while self.poses and self.poses[0][0] < t - max(self.window_s, 0.3):
            self.poses.pop(0)

    def along(self, window_s):
        """Speed along R2's front over the last window_s (m/s, negative = backwards), or None."""
        last = self.poses[-1] if self.poses else None
        if last is None:
            return None
        old = [p for p in self.poses if p[0] >= last[0] - window_s - 1e-9]
        t0, x0, y0, _ = old[0]
        if last[0] - t0 < window_s / 2:
            return None
        yaw = last[3]
        return ((last[1] - x0) * math.cos(yaw) + (last[2] - y0) * math.sin(yaw)) / (last[0] - t0)

    def speed(self):
        if len(self.poses) < 2 or self.poses[-1][0] - self.poses[0][0] < self.window_s / 2:
            return None
        (t0, x0, y0, _), (t1, x1, y1, _) = self.poses[0], self.poses[-1]
        return math.hypot(x1 - x0, y1 - y0) / (t1 - t0)

    def steady(self):
        """The middle one of the speeds from pose to pose: one scan matched off (a 9 cm jump in a curve, 2026-12-31)
        moves speed() for the whole window, and this one not. A runaway goes fast in every step."""
        v = sorted(math.hypot(b[1] - a[1], b[2] - a[2]) / (b[0] - a[0]) for a, b in zip(self.poses, self.poses[1:]) if b[0] > a[0])
        return v[len(v) // 2] if v else 0.0

    BRAKE_S = 1.0
    PIVOT_M = 0.30      # m: turning on one foot (the other slips) the middle of R2 goes round it: 0.15 m/s at 30 deg/s
    PIVOT_MAX = 0.7     # rad/s of turn that count at most

    def turning(self):
        """m/s that R2's own turn may move its middle, by the turn the lidar measured (0 going straight)."""
        if len(self.poses) < 2 or self.poses[-1][0] - self.poses[0][0] < self.window_s / 2:
            return 0.0
        a, b = self.poses[0], self.poses[-1]
        w = abs(math.remainder(b[3] - a[3], 2 * math.pi)) / (b[0] - a[0])
        return self.PIVOT_M * min(w, self.PIVOT_MAX)

    def runaway(self, t, asked):
        """asked: the speed the navigation asks now (m/s, 0 when stopped). What it asked over the last
        BRAKE_S counts too: a 40 kg R2 needs a moment to brake (0.17 m/s just after a stop was no runaway)."""
        self.asked = [(ta, a) for (ta, a) in getattr(self, "asked", []) if ta > t - self.BRAKE_S] + [(t, abs(asked))]
        asked = max(a for _, a in self.asked)
        v = self.speed()
        if v is None or (self.poses and t - self.poses[-1][0] > self.window_s):
            self.since = None
            return False
        if min(v, self.steady()) <= math.hypot(asked, self.turning()) + self.margin:     # 2026-12-31: two turns on the spot taken for runaways
            self.since = None
            return False
        if self.since is None:
            self.since = t
        return t - self.since >= self.hold_s


def foot_tick(fresh, auto_on, drive, turn, stopped):
    """What to send for the feet on one bridge tick: (line or None, stopped).

    Same idea as dome_tick. With the autonomous mode off nothing is sent at all, not even
    a stop: the Mega has already stopped the feet and would only answer ERR.
    """
    if not auto_on:
        return None, True
    if fresh and (drive, turn) != (0, 0):
        return foot_line(drive, turn), False
    if not stopped:
        return FOOT_STOP, True
    return None, True


CALIBRATE_MAX_UNITS = 40       # foot_calibrate: ~0.9 m/s on a 40 kg droid, whatever it asks (calib_guard)


def foot_source(calibrate, calibrate_fresh, nav, nav_fresh):
    """What drives the feet on one tick: ((drive, turn), fresh). A calibration run (foot_calibrate on
    /foot/calibrate_units) wins while its units are fresh, so a mode's own 'still' Twists (the come
    mode sends them 10 times a second while it waits) do not cut it into jerks."""
    if calibrate_fresh:
        return (_clamp(int(calibrate[0]), CALIBRATE_MAX_UNITS), _clamp(int(calibrate[1]), CALIBRATE_MAX_UNITS)), True
    return nav, nav_fresh


def switched_on(seen):
    """The autonomous mode went off and then on again while we waited: seen is the list of
    /r2/auto_mode values received (the first one is the latched state). A mode already on when we
    start does not count: the run starts only when someone presses the combo for it."""
    off = False
    for on in seen:
        if not on:
            off = True
        elif off:
            return True
    return False


def impact_lines(auto_on):
    """What to send when the IMU reports an impact (/imu/impact): the autonomous mode off, so the Mega
    stops the feet at once and leaves them to the stick. Nothing when it is off already."""
    return ["ROS:AUTO:0\n"] if auto_on else []


LEVEL_MAX_TILT = 10.0     # degrees: standing on its feet R2 never reads this much, unless the levelling is wrong


def level_problem(status, status_age, tilt, tilt_age):
    """Why an automatic mode must not start because of the IMU's levelling, or "" when it may. status: the
    last /imu/status (dict or None), tilt: the last /imu/tilt (degrees); ages in s, None = never heard.
    "levelled" alone is not enough: 2026-12-28 it had an old levelling and read 35 degrees standing still.
    No IMU, or one not in use, is not a levelling problem: the turn loop already looks after that."""
    if status is None or status_age is None or status_age > 3.0:
        return ""
    if not status.get("connected") or not status.get("in_use", True):
        return ""
    if not status.get("levelled"):
        return "the IMU is not levelled"
    if tilt is not None and tilt_age is not None and tilt_age <= 1.0 and tilt > LEVEL_MAX_TILT:
        return f"the IMU is not level: it reads {tilt:.0f} degrees"
    return ""


_AUTO_LINE = re.compile(r"AUTO (?:ON(?: ([a-z]+))?|OFF ([a-z]+))$")
_BIND_OK = re.compile(r"BIND OK ([A-Z0-9_]+) ([a-z]+)$")
_BIND_ERR = re.compile(r"ERR (BIND FULL|unknown combo|unknown mode)$")
_TRACK_LINE = re.compile(r"TRACK (ON|OFF ([a-z]+))$")


def _parse_mode_line(pattern, line):
    m = pattern.search(line.strip())
    if m is None:
        return None
    return (True, "") if m.group(1) == "ON" else (False, m.group(2))


def parse_auto_line(line):
    """"AUTO ON <mode>" -> (True, mode), plain "AUTO ON" (old firmware) -> (True, "goto"),
    "AUTO OFF <reason>" -> (False, reason), anything else -> None.

    Matched at the end of the line: the MarcDuino echo can leave a partial line in front.
    """
    m = _AUTO_LINE.search(line.strip())
    if m is None:
        return None
    if m.group(2) is not None:
        return False, m.group(2)
    return True, m.group(1) or "goto"


def bind_lines(bindings):
    """The lines that give the Mega its combo bindings: clear, then one per combo (sorted)."""
    return ["ROS:BIND:CLEAR\n"] + [f"ROS:BIND:{c},{m}\n" for c, m in sorted(bindings.items())]


def bind_refusal(text):
    """What to say about a refused binding (parse_bind_reply's ERR text). "unknown mode": the Mega's
    firmware is older than modes.yaml (a new mode such as explore): it needs updating."""
    if text == "unknown mode":
        return ("unknown mode: update the Mega firmware (ShadowMD Lite), it does not know every mode in"
                " modes.yaml (explore is new)")
    return text


def bind_log_line(reply):
    """parse_bind_reply's answer -> the line for the console's Mega log when the Mega refused a
    binding (with what to do about it), else None."""
    if not reply or reply[0] != "ERR":
        return None
    return f"Mega refused a binding: {bind_refusal(reply[1])}"


def parse_bind_reply(line):
    """The Mega's answer to ROS:BIND: ("OK", combo, mode), ("CLEAR",), ("RESET",),
    ("ERR", text), or None for any other line."""
    line = line.strip()
    m = _BIND_OK.search(line)
    if m:
        return "OK", m.group(1), m.group(2)
    if line.endswith("BIND CLEAR"):
        return ("CLEAR",)
    if line.endswith("BIND RESET"):
        return ("RESET",)
    m = _BIND_ERR.search(line)
    return ("ERR", m.group(1)) if m else None


class BindWatch:
    """The combo bindings until the Mega confirms each one (BIND OK): sent again every retry_s, at
    most tries times. On 2026-12-19, after a restart, the Mega lost the ones sent while it booted
    and PS + L2 did nothing; a fixed wait was not enough."""

    def __init__(self, retry_s=2.0, tries=8):
        self.retry_s, self.tries = retry_s, tries
        self.pending, self.at, self.count = set(), None, 0
        self.rejected = set()        # combos the Mega refused (ERR): not sent again until it boots again
        self.order, self.cursor = [], 0
        self.said = False            # gave_up already told

    def sent(self, now, bindings, fresh=False):
        """The bindings went out now. fresh: a new start (the Mega booted, the port opened, modes
        reloaded): the tries count again from 0 and a refused combo gets another chance (2026-12-19
        review: the count never went back to 0, so after 8 sends it never retried again)."""
        if fresh:
            self.count, self.rejected, self.said = 0, set(), False
        self.order = sorted(bindings)               # the Mega answers in bind_lines' order
        self.cursor = 0
        self.pending = set(bindings) - self.rejected
        self.at = now
        self.count += 1

    def reply(self, bind):
        """A parse_bind_reply answer. "ERR unknown mode" does not name the combo: it is the one in
        bind_lines' order after the last OK; before, it stayed pending for ever and the whole list
        went out 8 times."""
        if not bind:
            return
        if bind[0] == "CLEAR":
            self.cursor = 0
        elif bind[0] == "OK":
            self.pending.discard(bind[1])
            if bind[1] in self.order:
                self.cursor = self.order.index(bind[1]) + 1
        elif bind[0] == "ERR" and self.cursor < len(self.order):
            combo = self.order[self.cursor]
            self.rejected.add(combo)
            self.pending.discard(combo)
            self.cursor += 1

    def gave_up(self, now):
        """True once: the last try went out retry_s ago and something is still not confirmed."""
        if self.said or not self.pending or self.count < self.tries or now - self.at < self.retry_s:
            return False
        self.said = True
        return True

    def due(self, now):
        return (bool(self.pending) and self.at is not None and now - self.at >= self.retry_s
                and self.count < self.tries)


class BootGate:
    """Opening the port resets the Mega, and it boots for ~5 s (USB, Sabertooth bus). Nothing goes
    until it says it booted ("AUTO OFF boot"), or timeout_s after the port opened when it says nothing
    (a Mega that did not reset). 2026-12-24: the hello (76 bytes) sent 3 s after opening overran the
    booting Mega's 64-byte buffer; the cut binding joined the next line -> "ERR unknown mode"."""

    def __init__(self, timeout_s=8.0):
        self.timeout_s = timeout_s
        self.waiting, self.at = False, None

    def opened(self, now):
        self.waiting, self.at = True, now

    def due(self, now):
        """The Mega said nothing in timeout_s: say hello anyway."""
        return self.waiting and now - self.at >= self.timeout_s

    def booted(self):
        """The Mega's boot line: True once (time for the hello), False when not waiting for it."""
        was = self.waiting
        self.waiting = False
        return was

    def release(self):
        self.waiting = False


def loop_json(want, seen, drive_u, drive, w_want, gyro, turn_u, turn, warning="", jams=(0, 0)):
    """/foot/loop: what the speed and turn loops did (the journal's "loop:" line), for the run
    history. A missing or non-finite measure is null."""
    import json

    def r(v):
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            return None
        return round(v, 3)
    return json.dumps({"want": r(want), "seen": r(seen), "drive_u": r(drive_u), "drive": r(drive),
                       "w_want": r(w_want), "gyro": r(gyro), "turn_u": r(turn_u), "turn": r(turn),
                       "jams": jams[0], "turn_jams": jams[1], "warning": warning})


SILENT_OFF_REASONS = ("boot", "disconnected")


def auto_transition(old_mode, on, detail):
    """What an AUTO line means: (mode, reason, sound) for the new state.

    detail is the mode when on, the reason when off. mode is "" when off, reason "" when on.
    sound is None, ("sound_on", mode) when a mode switched on or changed, or
    ("sound_off", old_mode) when a mode went off for a real reason (not boot or a lost port).
    """
    mode = detail if on else ""
    reason = "" if on else detail
    if on and mode != old_mode:
        return mode, reason, ("sound_on", mode)
    if not on and old_mode and reason not in SILENT_OFF_REASONS:
        return mode, reason, ("sound_off", old_mode)
    return mode, reason, None


def lines_for_mega_line(line, bindings):
    """What to send back for a line the Mega printed: the bindings after it boots, else nothing."""
    if parse_auto_line(line) == (False, "boot"):
        return bind_lines(bindings)
    return []


def parse_track_line(line):
    """Same as parse_auto_line, for face tracking: "TRACK ON" / "TRACK OFF <reason>"."""
    return _parse_mode_line(_TRACK_LINE, line)


def is_auto_off_error(line):
    """The Mega refused a ROS:FOOT: because the mode is off: our idea of the mode is stale."""
    return line.strip() == "ERR FOOT AUTO OFF"


def command_allowed(cmd, prefixes):
    """Only commands starting with one of the allowed prefixes go through (case-insensitive)."""
    cmd = cmd.strip()
    return bool(cmd) and "\n" not in cmd and any(cmd.upper().startswith(p.upper()) for p in prefixes)


def is_error(line):
    return line.startswith("ERR")


def units_to_twist(drive_units, turn_units, drive_per_mps, turn_per_radps):
    """Sabertooth (drive, turn) -> (m/s, rad/s): the inverse of twist_to_units."""
    return drive_units / drive_per_mps, turn_units / turn_per_radps


def calibration_factor(units, measured, seconds, turning):
    """Units per m/s (measured = metres covered) or per rad/s (measured = full turns)."""
    amount = measured * 2 * math.pi if turning else measured
    return units / (amount / seconds)


# ---------- virtual PS3 Navs (the console's Remote window; VirtualPad.h on the Mega) ----------
PAD_BUTTONS_MASK = 0x03FF          # the 10 buttons of a Nav (bit order as DroidButton)
_PAD_REPORT = re.compile(r"^PAD F:(real|virtual|none) D:(real|virtual|none)$")


def pad_line(pad, buttons, x, y):
    """One Nav's whole state for the Mega: ROS:PAD:<F|D>,<buttons hex>,<x>,<y>."""
    b = int(buttons) & PAD_BUTTONS_MASK
    return f"ROS:PAD:{pad},{b:04X},{min(255, max(0, int(x)))},{min(255, max(0, int(y)))}\n"


# padawan360 (our fork with ROS2D2) has one Xbox 360 controller instead of two Navs: its own report, and that is
# how the bridge knows which firmware the Mega runs
XPAD_BUTTONS_MASK = 0x1FFFF        # UP RIGHT DOWN LEFT L1 L2 L3 R1 R2 R3 BACK START XBOX A B X Y
_XPAD_REPORT = re.compile(r"^PAD X:(real|virtual|none)$")


def parse_xpad_report(line):
    """"PAD X:virtual" -> "virtual", or None."""
    m = _XPAD_REPORT.match(line.strip())
    return m.group(1) if m else None


def xpad_line(buttons, lx, ly, rx, ry):
    """The virtual Xbox controller's whole state: ROS:PAD:X,<buttons hex>,<lx>,<ly>,<rx>,<ry>."""
    axes = ",".join(str(min(255, max(0, int(v)))) for v in (lx, ly, rx, ry))
    return f"ROS:PAD:X,{int(buttons) & XPAD_BUTTONS_MASK:05X},{axes}\n"


_PAD_CUT = re.compile(r"^PAD CUT (F|D)$")


def parse_pad_cut(line):
    """"PAD CUT D" (the real Nav cut a virtual press on that Nav) -> "D", or None."""
    m = _PAD_CUT.match(line.strip())
    return m.group(1) if m else None


def parse_pad_report(line):
    """"PAD F:real D:none" -> {"F": "real", "D": "none"}, or None."""
    m = _PAD_REPORT.match(line.strip())
    return {"F": m.group(1), "D": m.group(2)} if m else None


MAX_LINE = 8192          # bytes without a newline before they are thrown away (noise, not a line)


def split_lines(buf, data):
    """(complete lines, what is left) after `data` arrives on top of `buf` (bytes). A carriage return
    ends a line as a newline does (the Mega sends either); more than MAX_LINE bytes with no newline
    is noise and is thrown away."""
    *lines, buf = (buf + data).replace(b"\r", b"\n").split(b"\n")
    if len(buf) > MAX_LINE:
        buf = b""
    return lines, buf
