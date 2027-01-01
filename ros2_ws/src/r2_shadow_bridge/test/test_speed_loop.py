"""SpeedLoop against a pretend R2: 40 kg, power (not speed) from the Sabertooth, a least force that
moves it (static friction), and inertia. Two floors: carpet and the hard floor of 2026-12-19."""
from r2_shadow_bridge.protocol import SpeedLoop

DT = 0.05


class Droid:
    """Units -> speed with inertia; below `breakaway` units it does not start moving."""

    def __init__(self, breakaway, per_unit, tau=0.8, friction_units=None):
        self.breakaway, self.per_unit, self.tau = breakaway, per_unit, tau
        self.friction = breakaway * 0.6 if friction_units is None else friction_units
        self.v = 0.0

    def step(self, units, dt=DT):
        if self.v == 0.0 and units < self.breakaway:
            return 0.0
        target = max(0.0, (units - self.friction) * self.per_unit)
        self.v += (target - self.v) * min(1.0, dt / self.tau)
        if self.v < 0.005 and units < self.breakaway:
            self.v = 0.0
        return self.v


CARPET = dict(breakaway=20, per_unit=0.035)
HARD_FLOOR = dict(breakaway=14, per_unit=0.05)       # 20 units ran up to 0.47 m/s


def run(loop, droid, asked, s, t0=0.0):
    t, vs, us = t0, [], []
    while t < t0 + s - 1e-9:
        u = loop.step(t, asked, droid.v)
        us.append(u)
        vs.append(droid.step(u))
        t += DT
    return vs, us


def test_it_reaches_the_asked_speed_on_both_floors_without_running_away():
    for floor in (CARPET, HARD_FLOOR):
        loop, droid = SpeedLoop(), Droid(**floor)
        vs, us = run(loop, droid, 0.16, 8.0)
        assert abs(sum(vs[-20:]) / 20 - 0.16) < 0.04, floor       # there, the last second
        assert max(vs) < 0.16 + 0.12, floor                        # never far above it
        assert max(us) <= loop.max_units


def test_the_start_is_progressive():
    loop, droid = SpeedLoop(), Droid(**CARPET)
    _, us = run(loop, droid, 0.16, 1.0)
    assert us[0] <= 2 and all(b - a <= 1.0 for a, b in zip(us, us[1:]))   # ~10-20 units a second up


def test_a_stop_is_at_once():
    loop, droid = SpeedLoop(), Droid(**HARD_FLOOR)
    run(loop, droid, 0.16, 5.0)
    assert loop.step(5.0, 0.0, droid.v) == 0


def test_too_fast_comes_down_quickly():
    loop, droid = SpeedLoop(), Droid(**HARD_FLOOR)
    run(loop, droid, 0.3, 5.0)
    vs, _ = run(loop, droid, 0.1, 3.0, t0=5.0)
    assert vs[-1] < 0.18


def test_never_above_the_ceiling_and_stuck_gives_up():
    loop = SpeedLoop(max_units=35, stuck_s=3.0)
    droid = Droid(breakaway=99, per_unit=0.05)            # against a wall: never moves
    _, us = run(loop, droid, 0.16, 8.0)
    assert max(us) <= 35 and us[-1] == 0 and loop.stuck


def test_backwards_is_negative_units():
    loop = SpeedLoop()
    us = [loop.step(i * DT, -0.15, 0.0) for i in range(20)]
    assert us[-1] < 0 and min(us) >= -loop.max_units


def run_lagged(loop, droid, asked, s, lag_s=0.3, noise=0.02, seed=1):
    """The lidar's speed comes late (rf2o at 10 Hz over a window) and jittery."""
    import random
    rnd = random.Random(seed)
    hist, t, vs, us = [], 0.0, [], []
    while t < s - 1e-9:
        old = [v for (tt, v) in hist if tt <= t - lag_s]
        seen = (old[-1] if old else 0.0) + rnd.uniform(-noise, noise)
        u = loop.step(t, asked, seen)
        v = droid.step(u)
        hist.append((t, v))
        us.append(u)
        vs.append(v)
        t += DT
    return vs, us


def test_late_and_jittery_measure_still_settles_without_running_away():
    for floor in (CARPET, HARD_FLOOR):
        loop, droid = SpeedLoop(), Droid(**floor)
        vs, us = run_lagged(loop, droid, 0.16, 12.0)
        last = vs[-60:]
        assert abs(sum(last) / len(last) - 0.16) < 0.05, floor
        assert max(vs) < 0.16 + 0.06, (floor, max(vs))          # 2026-12-19 it went 0.47


def test_a_bit_slower_than_r2_can_go_goes_at_the_least_it_can():
    # 2026-12-19: the navigation asked 0.12 near an obstacle, the loop stood still and the navigation
    # waited forever (it thought R2 crept on). Half the least speed or more: the least speed.
    loop = SpeedLoop()
    t = 0.0
    for _ in range(40):
        loop.step(t, 0.10, 0.0)
        t += DT
    assert loop.u > 0
    loop2 = SpeedLoop()
    assert loop2.step(0.0, 0.05, 0.0) == 0 and loop2.step(1.0, 0.05, 0.0) == 0


def test_much_slower_than_r2_can_go_is_standing_still():
    # 2026-12-19: near an obstacle the navigation asked 0.03-0.09 m/s; R2 broke away at ~0.2,
    # slowed to a stop and lunged again (0.42 m/s, the runaway watch stopped it)
    for floor in (CARPET, HARD_FLOOR):
        loop, droid = SpeedLoop(), Droid(**floor)
        vs, us = run_lagged(loop, droid, 0.05, 6.0)
        assert max(us) == 0 and max(vs) == 0.0


def test_every_break_away_eases_off_not_only_the_first():
    loop, droid = SpeedLoop(), Droid(**HARD_FLOOR)
    run_lagged(loop, droid, 0.16, 6.0)
    droid.v = 0.0                                        # stopped by something (a bump, a hand)
    t = 6.0
    seen = []
    for i in range(80):
        u = loop.step(t, 0.16, droid.v)
        seen.append(droid.step(u))
        t += DT
    assert max(seen) < 0.16 + 0.08, max(seen)


def test_standing_again_means_the_next_break_away_eases_again():
    loop = SpeedLoop()
    t = 0.0
    for v in [0.0] * 30 + [0.2] * 10 + [0.0] * 5:
        loop.step(t, 0.16, v)
        t += DT
    u = loop.u
    loop.step(t, 0.16, 0.2)                             # breaks away again
    assert loop.u <= u * loop.ease + 1.0


def test_moving_the_wrong_way_stops_it():
    # a sign the wrong way round (drive inverted, IMU yaw inverted...): never push on
    loop = SpeedLoop()
    t, us = 0.0, []
    for i in range(40):
        us.append(loop.step(t, 0.2, 0.0 if i < 20 else -0.1))
        t += DT
    assert us[-1] == 0 and loop.wrong_way


def test_the_turn_uses_the_same_loop_with_its_own_moving_threshold():
    loop = SpeedLoop(max_units=30, moving=0.05, min_speed=0.15)
    assert loop.MOVING == 0.05
    assert loop.step(0.0, 0.1, 0.0) == 0                 # below its least turn: standing


from r2_shadow_bridge.protocol import turn_ask


def test_turn_ask_turns_in_place_at_least_at_the_least_turn():
    # 2026-12-19 driving by hand: in place R2 turns at 0.5-1.3 rad/s; asked 0.15 it hardly moved.
    # Rolling it turns easily at 0.2-0.6: small corrections while driving go through.
    assert turn_ask(0.0, 0.08, 0.12, 0.5, 0.1) == 0.5         # searching slowly in place: the least R2 turns
    assert turn_ask(0.0, -0.3, 0.12, 0.5, 0.1) == -0.5
    assert turn_ask(0.2, 0.05, 0.12, 0.5, 0.1) == 0.0         # a tiny correction while driving: none
    assert turn_ask(0.2, 0.2, 0.12, 0.5, 0.1) == 0.2          # a real one: as asked
    assert turn_ask(0.0, 0.0, 0.12, 0.5, 0.1) == 0.0


# fitted to the droid's log 2026-12-19 20:48: breaks away at ~26 units, then 20-23 units run it
# from 0.08 to 0.46 m/s in ~2 s (the navigation asked up to 0.35, then braked to 0.16)
REAL_DROID = dict(breakaway=26, per_unit=0.06, tau=2.5, friction_units=12)


def run_profile(loop, droid, profile, s, lag_s=0.3, noise=0.01, seed=1):
    import random
    rnd = random.Random(seed)
    hist, t, out = [], 0.0, []
    while t < s - 1e-9:
        old = [v for (tt, v) in hist if tt <= t - lag_s]
        seen = (old[-1] if old else 0.0) + rnd.uniform(-noise, noise)
        v = droid.step(loop.step(t, profile(t), seen))
        hist.append((t, v))
        out.append((t, profile(t), v))
        t += DT
    return out


def test_it_sees_the_droid_speeding_up_and_eases_before_it_runs_away():
    # what the navigation asks: up at 0.25 m/s² to 0.25 (its max), then braking for an obstacle
    nav = lambda t: min(0.25, 0.25 * t) if t < 6 else max(0.12, 0.25 - 0.25 * (t - 6))   # noqa: E731
    for floor in (REAL_DROID, HARD_FLOOR, CARPET):
        out = run_profile(SpeedLoop(), Droid(**floor), nav, 10.0)
        assert max(v - want for (_, want, v) in out) < 0.10, floor      # it went 0.46 asking 0.16


def test_once_moving_it_eases_down_gently_and_never_below_its_hold():
    # 2026-12-19 21:00 on the droid: at 0.29 asking 0.25 the loop went 22 -> 0 units in 0.7 s,
    # R2 stopped dead (the Sabertooth brakes) and lunged again: "va a golpes"
    loop = SpeedLoop()
    t, us = 0.0, []
    for v in [0.0] * 40 + [0.05, 0.1, 0.2, 0.3] + [0.35] * 30:
        us.append(loop.step(t, 0.2, v))
        t += DT
    broke = us[39]
    after = us[40:]
    assert min(after) >= int(broke * loop.hold_f) - 1
    assert all(a - b <= 20 * DT + 1 for a, b in zip(after, after[1:]))


def test_turn_ask_rolling_correction_is_not_an_in_place_turn():
    assert turn_ask(0.075, 0.03, 0.12, 0.5, 0.1) == 0.0      # rolls at 0.12: a tiny correction is dropped
    assert turn_ask(0.075, 0.2, 0.12, 0.5, 0.1) == 0.2       # rolling: as asked
    assert turn_ask(0.05, 0.03, 0.12, 0.5, 0.1) == 0.5       # standing (below v_min/2): the least that turns
    assert turn_ask(0.0, -0.1, 0.12, 0.5, 0.1) == -0.5


# 2026-12-28 on the droid: the lidar saw something in the circle for one scan, again and again (38 stops in
# 69 s). Each stop took the power back to 0 and it needed 1-2 s to break away again: "va a golpes".
FLOOR_28 = dict(breakaway=14, per_unit=0.03, tau=0.8)


def blinks(every_s=3.0, stop_s=0.1, v=0.16):
    return lambda t: 0.0 if t >= every_s and t % every_s < stop_s else v


def still_share(out, after=3.0):
    vs = [v for (t, _, v) in out if t >= after]
    return sum(v < 0.03 for v in vs) / len(vs)


def test_after_a_short_stop_it_starts_near_the_power_that_moved_it():
    before = run_profile(SpeedLoop(), Droid(**FLOOR_28), blinks(), 30.0)
    after = run_profile(SpeedLoop(restart=0.7), Droid(**FLOOR_28), blinks(), 30.0)
    assert still_share(after) < 0.7 * still_share(before)
    assert max(v for (_, _, v) in after) <= max(v for (_, _, v) in before) + 0.02     # and it lunges no more


def broke_away(loop, t, at_units, sign=1):
    """Drive loop until it reaches at_units standing, then moving; returns the time after."""
    while abs(loop.step(t, 0.16 * sign, 0.0)) < at_units:
        t += DT
    loop.step(t + DT, 0.16 * sign, 0.08 * sign)
    return t + 2 * DT


def test_the_stop_itself_is_still_at_once_and_stays():
    loop = SpeedLoop(restart=0.7)
    t = broke_away(loop, 0.0, 16)
    for _ in range(20):
        assert loop.step(t, 0.0, 0.0) == 0
        t += DT


def test_a_restart_never_starts_at_the_power_that_breaks_away():
    loop = SpeedLoop(restart=0.7)
    t = broke_away(loop, 0.0, 16)
    loop.step(t, 0.0, 0.0)
    first = loop.step(t + DT, 0.16, 0.0)
    assert 10 <= first <= 13


def test_one_hard_start_does_not_raise_the_next_ones():
    loop = SpeedLoop(restart=0.7)                 # 28 units once (a bump), 15 the other times
    t = 0.0
    for units in (15, 28):
        t = broke_away(loop, t, units)
        loop.step(t, 0.0, 0.0)
        t += DT
    assert loop.step(t, 0.16, 0.0) <= 12


def test_a_long_stop_or_the_other_way_starts_from_zero():
    loop = SpeedLoop(restart=0.7, restart_s=3.0)
    t = broke_away(loop, 0.0, 16)
    loop.step(t, 0.0, 0.0)
    assert loop.step(t + 4.0, 0.16, 0.0) <= 8     # one step's ramp (dt is capped), not the remembered power
    loop = SpeedLoop(restart=0.7)
    t = broke_away(loop, 0.0, 16)
    loop.step(t, 0.0, 0.0)
    assert abs(loop.step(t + DT, -0.16, 0.0)) <= 1


def test_still_rolling_when_it_is_asked_again_it_does_not_push():
    loop = SpeedLoop(restart=0.7)
    t = broke_away(loop, 0.0, 16)
    loop.step(t, 0.0, 0.12)
    assert loop.step(t + DT, 0.16, 0.12) <= 8     # rolling needs far less than starting


def test_reset_from_outside_forgets_it():
    loop = SpeedLoop(restart=0.7)                 # the bridge resets it when a loop gives up
    t = broke_away(loop, 0.0, 16)
    loop.reset()
    assert loop.step(t, 0.16, 0.0) <= 1


def test_going_on_while_still_rolling_is_not_taken_for_a_break_away():
    loop = SpeedLoop(restart=0.7)
    t = broke_away(loop, 0.0, 16)
    for _ in range(4):                            # stops of one scan, R2 rolling all the time
        loop.step(t, 0.0, 0.12)
        loop.step(t + DT, 0.16, 0.12)
        t += 2 * DT
    loop.step(t, 0.0, 0.0)
    assert 10 <= loop.step(t + DT, 0.16, 0.0) <= 13


def one_scan_stops(t):
    """As the droid's navigation did: a stop of one scan every 2 s, then 0.025, 0.05, 0.075 m/s."""
    p = t % 2.0
    return 0.0 if p < 0.1 else 0.025 if p < 0.2 else 0.05 if p < 0.3 else 0.075


def test_a_floor_that_needs_more_power_is_learned_across_the_stops():
    before = run_profile(SpeedLoop(), Droid(**REAL_DROID), one_scan_stops, 40.0)
    assert still_share(before) == 1.0             # 2 s are not enough to get to 26 units: it never moved
    after = run_profile(SpeedLoop(restart=0.7), Droid(**REAL_DROID), one_scan_stops, 40.0)
    assert still_share(after, after=10.0) < 0.6
    assert max(v for (_, _, v) in after) < 0.27   # 0.12 (the least it goes) + the runaway margin


def test_what_it_pushed_without_moving_is_forgotten_after_a_long_stop():
    loop, t = SpeedLoop(restart=0.7), 0.0
    while loop.step(t, 0.16, 0.0) < 20:
        t += DT
    loop.step(t, 0.0, 0.0)
    assert 14 <= loop.step(t + DT, 0.16, 0.0) <= 18
    loop.step(t + 2 * DT, 0.0, 0.0)
    assert loop.step(t + 6.0, 0.16, 0.0) <= 8


def test_two_stops_in_a_row_do_not_forget_what_it_pushed():
    loop, t = SpeedLoop(restart=0.7), 0.0
    while loop.step(t, 0.16, 0.0) < 20:
        t += DT
    for asked in (0.0, 0.16, 0.16, 0.0):          # hardly started again, and another one-scan stop
        t += DT
        loop.step(t, asked, 0.0)
    assert loop.step(t + DT, 0.16, 0.0) >= 14


class Heavy:
    """R2 as the runs of 2026-12-28 show it: it gathers speed like a mass, it needs more power to start
    than to keep going (more still when it goes slowly) and the lidar sees the speed ~0.4 s late."""

    def __init__(self, accel=0.045, drag=0.4, roll=10, start=16, late=0.22, seed=1):
        import random
        self.a, self.b, self.roll, self.start, self.late = accel, drag, roll, start, late
        self.rnd = random.Random(seed)
        self.patch = [self.rnd.uniform(-1.5, 1.5) for _ in range(300)]

    def drive(self, loop, asked, s=30.0):
        import math
        dt, v, x, u, meas, pos, sent, out = 0.02, 0.0, 0.0, 0, 0.0, [0.0] * 60, [0] * 10, []
        for i in range(int(s / dt)):
            if i % 5 == 0:
                k = int(self.late / dt)
                meas = (pos[-1 - k] - pos[-16 - k]) / 0.3 + self.rnd.gauss(0, 0.008)
            if i % 3 == 0:
                u = loop.step(i * dt, asked, meas)
            sent.append(u)
            u_now = sent[-5]
            if v > 0 or u_now >= self.start:
                f = self.roll + self.patch[int(x / 0.25) % 300] + (self.start - self.roll) * 0.6 * math.exp(-v / 0.03)
                v = max(0.0, max(v, 1e-3) + dt * (self.a * (u_now - f) - self.b * v))
            x += v * dt
            pos.append(x)
            out.append(v)
        return out


FLOORS = [dict(), dict(roll=8, start=13), dict(accel=0.04, roll=13, start=20), dict(accel=0.055, drag=0.6, roll=7, start=11),
          dict(accel=0.035, roll=15, start=24)]


def feet_loop(**over):
    return SpeedLoop(**dict(dict(restart=0.7, push=25.0, lead_s=0.35), **over))


def swing(vs):
    return max(vs[250:]) - min(vs[250:])           # after 5 s


def test_it_rolls_steadily_instead_of_stopping_every_2_s():
    old = Heavy().drive(SpeedLoop(restart=0.7), 0.12)
    assert swing(old) > 0.10                        # the jerks of 2026-12-28
    for f in FLOORS:
        for asked in (0.12, 0.2, 0.3):
            vs = Heavy(**f).drive(feet_loop(), asked)
            assert min(vs[250:]) > 0.3 * asked, (f, asked)       # it never stands still
            mean = sum(vs[250:]) / len(vs[250:])
            assert abs(mean - asked) < 0.04, (f, asked, mean)
            assert max(vs) < asked + 0.15, (f, asked)            # never a runaway


def test_with_push_a_stop_is_still_at_once_and_the_ceiling_holds():
    loop = feet_loop()
    broke_away(loop, 0.0, 15)
    assert loop.step(9.0, 0.0, 0.2) == 0
    loop, t = feet_loop(max_units=20), 0.0
    for _ in range(400):
        t += DT
        assert 0 <= loop.step(t, 0.4, 0.05) <= 20


def test_with_push_the_other_way_learns_afresh():
    loop, t = feet_loop(), 0.0
    for sign in (1, -1):
        for _ in range(60):
            t += DT
            assert loop.step(t, 0.2 * sign, 0.0 if loop.u < 15 else 0.1 * sign) * sign >= 0


def test_asked_to_slow_down_it_slows_down():
    # 2026-12-28 13:49: asked 0.08 (0.12 is the least it goes) it rolled on at 0.17-0.26 towards a wall
    for f in FLOORS:
        r2 = Heavy(**f)
        loop, dt, v, x, u, meas, pos, sent = feet_loop(), 0.02, 0.0, 0.0, 0, 0.0, [0.0] * 60, [0] * 10
        import math
        out = []
        for i in range(int(14 / dt)):
            t = i * dt
            if i % 5 == 0:
                k = int(r2.late / dt)
                meas = (pos[-1 - k] - pos[-16 - k]) / 0.3
            if i % 3 == 0:
                u = loop.step(t, 0.3 if t < 10 else 0.12, meas)
            sent.append(u)
            if v > 0 or sent[-5] >= r2.start:
                fr = r2.roll + (r2.start - r2.roll) * 0.6 * math.exp(-v / 0.03)
                v = max(0.0, max(v, 1e-3) + dt * (r2.a * (sent[-5] - fr) - r2.b * v))
            x += v * dt
            pos.append(x)
            out.append(v)
        assert max(out[int(11.2 / dt):]) < 0.17, (f, max(out[int(11.2 / dt):]))      # 1.2 s later


# ---------- the turn on the spot, and the feet slipping (2026-12-29) ----------
class Turning:
    """R2 turning on the spot as the runs of 2026-12-28/29 show it: ~28 units (23-34) to start, ~22 slow it down
    while it turns, 0.075 rad/s² per unit over that, and an uneven floor: it changes with where R2 points."""

    def __init__(self, seed, run=22, extra=5, rough=7, caught=False):
        import math
        import random
        self.rnd, self.w, self.a, self.caught = random.Random(seed), 0.0, 0.0, caught
        self.waves = [(self.rnd.uniform(0, 2 * math.pi), n, self.rnd.uniform(0.4, 1)) for n in (3, 7, 13)]
        self.run, self.extra, self.rough = run + self.rnd.uniform(-3, 3), extra + self.rnd.uniform(-2, 3), rough
        self.sent = [0, 0]

    def step(self, units):
        import math
        self.sent.append(units)
        u, dt = self.sent.pop(0), DT / 5
        shake = 0.012
        if self.caught:                                # a foot slips: it shakes, R2 does not turn
            return self.rnd.gauss(0, 0.06 if u > 25 else shake)
        for _ in range(5):
            f = self.run + self.rough * sum(g * math.sin(n * self.a + p) for p, n, g in self.waves) / 1.5
            if self.w < 0.01 and u < f + self.extra:
                self.w = 0.0
            else:
                self.w = max(0.0, self.w + (0.075 * (u - f) - 0.25 * self.w) * dt)
            self.a += self.w * dt
        return self.w + self.rnd.gauss(0, shake)


def turn_loop(**over):
    return SpeedLoop(**dict(dict(max_units=40, moving=0.05, up_per_s=20.0, min_speed=0.0, push=30.0, lead_s=0.2,
                                 start=14.0, gentle_from=24.0, roll=0.8, brake_from=0.2, restart=0.7, restart_s=30.0,
                                 jam_s=0.9, calm_s=0.15, climb=12.0), **over))


def old_turn_loop():
    return SpeedLoop(max_units=40, moving=0.05, up_per_s=20.0, min_speed=0.0)


def turns(make, n=40, s=6.0, **floor):
    """(s to start, share of the time almost standing once it turns, fastest) for each of n floors."""
    out = []
    for seed in range(n):
        loop, r2, seen, ws = make(), Turning(seed, **floor), 0.0, []
        for i in range(int(s / DT)):
            seen = r2.step(loop.step(i * DT, 0.52, seen))
            ws.append(r2.w)
        i = next((i for i, w in enumerate(ws) if w > 0.14), len(ws))
        after = ws[i + 10:] or [0.0]
        out.append((i * DT, sum(w < 0.09 for w in after) / len(after), max(ws)))
    return out


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs)


def test_a_turn_starts_sooner_and_does_not_stop_half_way():
    old, new = turns(old_turn_loop), turns(turn_loop)
    assert 1.4 < mean(x[0] for x in old) < 2.0          # as measured on the droid: 1.6 s
    assert mean(x[1] for x in old) > 0.02               # ...and almost standing now and then: the jerks
    assert mean(x[0] for x in new) < 0.75 * mean(x[0] for x in old)
    assert mean(x[1] for x in new) < 0.01
    assert max(x[2] for x in new) < 1.0 < max(x[2] for x in old)      # rad/s: no lurch


def test_on_a_smooth_floor_the_turn_does_not_lurch():
    assert max(x[2] for x in turns(turn_loop, run=11, extra=3, rough=2)) < 0.85      # asked 0.52


def test_a_slipping_foot_rests_and_tries_again_slower_then_gives_up():
    loop, r2, seen, us = turn_loop(), Turning(3, caught=True), 0.0, []
    for i in range(int(30 / DT)):
        us.append(loop.step(i * DT, 0.52, seen))
        seen = r2.step(us[-1])
        if loop.stuck:
            break
    assert loop.stuck and loop.jams == 3
    assert len(us) * DT < 16
    rests = [i for i in range(1, len(us)) if us[i] == 0 and us[i - 1] > 0]
    assert len(rests) == 3 and rests[0] * DT < 4.0      # the first stop: it was 8 s at 40 units
    assert sum(u >= 36 for u in us) * DT < 4.0          # little time at full power
    to_top = [next(j for j in range(a, len(us)) if us[j] >= 32) - a for a in (0, rests[0], rests[1])]
    assert to_top[0] < to_top[1] < to_top[2]            # each try slower


def test_a_turn_that_slows_down_does_not_get_a_lunge():
    # 2026-12-31: turning, a foot began to slip and the loop went from 8 to 40 units in 0.9 s
    def climbs(climb):
        loop, t, us = turn_loop(climb=climb), 0.0, []
        for i in range(80):
            t += DT
            us.append(loop.step(t, 0.52, 0.0 if i < 12 else 0.5 if i < 40 else 0.12))
        i = next(i for i in range(40, 80) if us[i] >= 24)
        return max(us[i + k] - us[i] for k in range(9) if i + k < 80)      # what it adds in the next 0.4 s
    assert climbs(12.0) <= 6 < climbs(0.0)


def test_shaking_does_not_hide_the_slip():
    # the old way: a reading of the shaking foot over 0.05 rad/s now and then started its 3 s afresh
    loop, t = old_turn_loop(), 0.0
    shaking = [0.0, 0.0, 0.06, 0.0, -0.05, 0.0, 0.07, -0.06]
    for i in range(160):
        t += DT
        loop.step(t, 0.52, shaking[i % 8])
    assert not loop.stuck                               # 8 s pushing
    loop, t = turn_loop(), 0.0
    for i in range(160):
        t += DT
        loop.step(t, 0.52, shaking[i % 8])
    assert loop.jams >= 1


def test_it_moves_after_a_jam_and_the_jams_are_forgotten():
    loop, t = turn_loop(), 0.0
    while not loop.jams:
        t += DT
        loop.step(t, 0.52, 0.0)
    assert loop.resting(t) and loop.step(t + 0.75, 0.52, 0.0) == 0
    t += 0.8
    assert 0 < loop.step(t, 0.52, 0.0) <= 15            # from low again
    for _ in range(40):
        t += DT
        loop.step(t, 0.52, 0.4)
    assert loop.jams == 0


def test_driving_against_a_hard_start_is_not_a_jam():
    # 24 units to break away and the lidar 0.4 s late: it must go, not rest
    r2, loop = Heavy(accel=0.035, roll=15, start=24), feet_loop(jam_s=1.2)
    assert mean(r2.drive(loop, 0.2)[250:]) > 0.15 and loop.jams == 0


def test_rolling_back_as_it_turns_is_not_a_sign_wrong_round():
    # 2026-12-29 13:38: asked to go on after a turn, still turning and rolling back at 0.10: the mode went off
    loop, t = feet_loop(jam_s=1.2), 0.0
    for i in range(30):
        t += DT
        loop.step(t, 0.12, -0.10, turning=i < 24)
        assert not loop.wrong_way
    loop, t = feet_loop(jam_s=1.2), 0.0
    while not loop.wrong_way:                           # straight on and pushing: it is, and it still stops
        t += DT
        loop.step(t, 0.12, -0.10)
        assert t < 2.0
    assert loop.step(t + DT, 0.12, -0.10) == 0


def test_the_turn_waits_for_r2_to_roll():
    from r2_shadow_bridge.protocol import turn_ceiling
    top = lambda want, seen: turn_ceiling(want, seen, 40, 0.12)
    assert top(0.3, 0.0) == top(0.3, None) == top(0.3, -0.1) == 0       # standing, or creeping back
    assert 15 < top(0.3, 0.08) < 25 and top(0.3, 0.2) == 40
    assert top(-0.15, -0.15) == 40 and top(-0.15, 0.1) == 0             # the same going back
    assert top(0.0, 0.0) == top(0.03, 0.0) == 40                        # on the spot nothing changes


def test_held_under_a_ceiling_it_is_not_jammed_and_goes_on_at_once():
    loop = turn_loop()
    out = [loop.step(i * DT, 0.52, 0.0, ceiling=0.0) for i in range(100)]
    assert set(out) == {0} and loop.jams == 0 and not loop.stuck
    assert loop.step(100 * DT, 0.52, 0.0, ceiling=40.0) >= 12           # not from 0 again
    assert loop.step(101 * DT, 0.52, 0.0, ceiling=6.0) == 6


class TwoFeet:
    """R2 on the floor of 2027-01-01: standing, a foot pushing back against the other holds it; 21 units straight on
    set it off. Rolling slowly, what it turns with is taken from what it rolls with. The Mega cuts the turn at 30."""

    def __init__(self, start=21):
        self.v, self.w, self.start, self.turned, self.sent = 0.0, 0.0, start, 0.0, [(0, 0)] * 4

    def step(self, drive, turn):
        self.sent.append((drive, max(-30, min(30, turn))))
        drive, turn = self.sent.pop(0)
        if self.v < 0.02 and (abs(turn) > 12 or drive < self.start):
            self.v = self.w = 0.0
            return
        self.v += (max(0.0, 0.0129 * drive - 0.006 * max(0, abs(turn) - 16)) - self.v) * DT / 0.5
        self.w += (turn / 50 * min(1.0, self.v / 0.12) - self.w) * DT / 0.3
        self.turned += self.w * DT


def curve(ceiling, s=8.0):
    from r2_shadow_bridge.protocol import turn_ceiling
    drive = SpeedLoop(max_units=35, push=25.0, lead_s=0.35, jam_s=1.2, restart=0.7)
    turn, r2, jams, rolled = turn_loop(), TwoFeet(), 0, 0
    for i in range(int(s / DT)):
        t = i * DT
        d = drive.step(t, 0.25, r2.v)
        u = turn.step(t, 0.52, r2.w, ceiling=turn_ceiling(0.25, r2.v, 40, 0.12) if ceiling else None)
        jams = max(jams, turn.jams)
        if turn.resting(t):                                             # both rest, as the bridge does
            drive.rest(t, turn.rest_until)
            d = u = 0
        r2.step(d, u)
        rolled += r2.v > 0.1
    return jams, r2.turned, rolled * DT


def test_from_standing_a_curve_rolls_first_instead_of_jamming():
    jams, turned, _ = curve(ceiling=False)
    assert jams >= 2 and turned < 0.2                                   # as it was: feet against each other
    jams, turned, rolled = curve(ceiling=True)
    assert jams == 0 and turned > 1.0 and rolled > 4
