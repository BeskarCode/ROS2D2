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
