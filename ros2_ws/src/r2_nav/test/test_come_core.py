# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Come here (come_core.Comer) on a tiny pretend world: one person standing still somewhere, R2's
body turning and driving with the decisions, the dome turning with the DM: speeds (as DomeEstimate
works it out), the lidar seeing the person as a few points across a 0.4 m wide body."""
import math
import os

from r2_dome_tracker.control import DomeEstimate, Gains
from r2_nav.come_core import (ALIGN_DOME_DEG, CALLED_SHOW_S, LOOK_AWAY_S, STUCK_S, TURN_TIMEOUT, Comer,
                              StarePreview, face_distance, min_size)
from r2_nav.follow_core import DOME_SEARCH, NEAR
from r2_nav.modes import parse_modes
from r2_nav.nav_core import parse_nav
from r2_sensors.config import load_sensors

SENSORS = load_sensors(os.path.join(os.path.dirname(__file__), "..", "..", "r2_sensors", "test", "sensors_tests.yaml"))
FLOOR = 0.28 / math.sin(math.radians(40))      # what the floor ToF reads on a flat floor
DT = 0.1
HFOV = 60.0
FACE_M = 0.16                                   # a face is about this wide


def come_cfg(**over):
    c = parse_modes("")["come"]
    c.update(over)
    return c


def clear_ranges(**over):
    r = {n: None for n in SENSORS if n != "lidar"}
    r["tof_floor"] = FLOOR
    r.update(over)
    return r


def comer(gains=None, **over):
    c = Comer(come_cfg(**over), parse_nav(""), SENSORS, HFOV, gains)
    c.start(0.0)
    return c


class World:
    """A person `dist` m away at `bearing_deg` (+ = right) from R2's front; the dome looking ahead."""

    def __init__(self, dist, bearing_deg, dome_deg=0.0):
        a = -math.radians(bearing_deg)
        self.px, self.py = dist * math.cos(a), dist * math.sin(a)
        self.x = self.y = self.yaw = 0.0
        self.dome = DomeEstimate()
        self.dome.angle = dome_deg
        self.wheels = True          # False: the feet do not move whatever they are told
        self.frontal = True
        self.visible = True
        self.lidar = True
        self.wall = None            # m: the lidar sees something this far along the person's bearing instead
        self.drift = 0.0            # deg the face slides sideways every tick, always the same way
        self.wobble = 0.0           # deg the face jumps side to side every tick
        self.invert = True          # the dome tracker's invert (its default): which way DM: + turns the dome

    def body(self):
        dx, dy = self.px - self.x, self.py - self.y
        c, s = math.cos(-self.yaw), math.sin(-self.yaw)
        return c * dx - s * dy, s * dx + c * dy

    def dist(self):
        return math.hypot(*self.body())

    def bearing(self):
        bx, by = self.body()
        return -math.degrees(math.atan2(by, bx))

    def scan(self):
        if not self.lidar:
            return []
        bx, by = self.body()
        d, a = math.hypot(bx, by), math.atan2(by, bx)
        d = self.wall if self.wall is not None else d
        half = math.atan2(0.2, d)
        return [(d * math.cos(a + k * half / 4), d * math.sin(a + k * half / 4)) for k in range(-4, 5)]

    def faces(self, t, i=0):
        if not self.visible:
            return []
        b = self.bearing() + (self.wobble if i % 2 else -self.wobble) + self.drift * i
        rel = b - self.dome.angle
        if abs(rel) > HFOV / 2:
            return []
        size = FACE_M / (2 * self.dist() * math.tan(math.radians(HFOV / 2)))
        return [(t, b, size, self.frontal, 0.5 + rel / HFOV, 0.4)]

    def move(self, d, dt=DT):
        if self.wheels:
            self.yaw += d.w * dt
            self.x += d.v * math.cos(self.yaw) * dt
            self.y += d.v * math.sin(self.yaw) * dt
        self.dome.update(d.dome, self.invert, dt)     # the dome tracker's gains may turn the other way


def run(c, w, steps, t0=0.0, extra=lambda t: [], lost=(), ranges=None, until=None):
    """Steps the world; returns [(t, decision)]. Stops early once until(decision) is true."""
    out = []
    for i in range(steps):
        t = t0 + i * DT
        d = c.step(t, w.faces(t, i) + extra(t), w.dome.angle, w.scan(), clear_ranges() if ranges is None else ranges,
                   lost)
        w.move(d)
        out.append((t, d))
        if until is not None and until(d):
            break
    return out


def states(out):
    return [d.state for _, d in out]


def first(out, state):
    return next(i for i, (_, d) in enumerate(out) if d.state == state)


def called(c, w, **kw):
    """Stares until R2 is called; returns the decisions up to and including the 'called' one."""
    out = run(c, w, 100, until=lambda d: d.state == "called", **kw)
    assert out[-1][1].state == "called"
    return out


def test_min_size_is_a_face_at_max_call_m():
    assert abs(min_size(4.0, HFOV) - FACE_M / (2 * 4.0 * math.tan(math.radians(HFOV / 2)))) < 1e-12
    assert min_size(2.0, HFOV) > min_size(4.0, HFOV)


def test_stare_calls_after_stare_s():
    c, w = comer(), World(2.0, 20)
    out = called(c, w)
    t, d = out[-1]
    assert abs(t - 2.5) <= 2 * DT and d.sound == "sound_called"
    assert all(x.state == "waiting" and x.v == 0 and x.w == 0 and x.sound is None for _, x in out[:-1])
    assert any(x.dome != 0 for _, x in out)                         # the dome went to look at the face
    stares = [x.stare for _, x in out[:-1]]
    assert stares == sorted(stares) and stares[-1] > 2.0
    nxt = c.step(t + DT, w.faces(t + DT), w.dome.angle, w.scan(), clear_ranges())
    assert nxt.state == "turning" and nxt.sound is None


def test_moving_face_does_not_call():
    c, w = comer(), World(2.0, 0)
    w.wobble = 0.05 * HFOV / 2                       # the box jumps 0.05 of the picture every tick
    out = run(c, w, 80)
    assert set(states(out)) == {"waiting"} and all(d.stare < 0.5 for _, d in out)


def test_side_face_does_not_call():
    c, w = comer(), World(2.0, 0)
    w.frontal = False
    out = run(c, w, 80)
    assert set(states(out)) == {"waiting"} and all(d.stare == 0 for _, d in out)


def test_far_face_does_not_call():
    c, w = comer(max_call_m=4.0), World(5.0, 0)
    out = run(c, w, 80)
    assert set(states(out)) == {"waiting"} and all(d.stare == 0 for _, d in out)
    c, w = comer(max_call_m=4.0), World(3.5, 0)
    assert called(c, w)[-1][1].state == "called"


def test_passer_by_does_not_steal_the_call():
    c, w = comer(), World(2.0, 10)

    def passer(t):           # a bigger face walking past on the left, not looking, from 1 to 2 s
        if 1.0 <= t < 2.0:
            return [(t, -40 + 20 * (t - 1.0), 0.2, False, 0.2, 0.4)]
        return []
    out = called(c, w, extra=passer)
    assert abs(out[-1][0] - 2.5) <= 2 * DT
    turn = run(c, w, 5, t0=out[-1][0] + DT)
    assert all(d.state == "turning" for _, d in turn) and turn[-1][1].w < 0          # to the right, to him


def test_turn_brings_dome_to_front():
    c, w = comer(), World(2.0, 60, dome_deg=50)
    t0 = called(c, w)[-1][0]
    out = run(c, w, 120, t0=t0 + DT, until=lambda d: d.state != "turning")
    turning = [d for _, d in out if d.state == "turning"]
    assert out[-1][1].state == "approaching"
    assert len(turning) * DT < TURN_TIMEOUT
    assert all(d.v == 0 for d in turning) and turning[5].w < 0                     # turns right, does not drive
    assert abs(w.dome.angle) <= ALIGN_DOME_DEG + 1 and abs(w.bearing()) < 10      # body and dome to the face


def test_lidar_does_not_confirm():
    c, w = comer(), World(2.0, 30)
    w.lidar = False                                   # a picture of a face on the wall: nobody there
    t0 = called(c, w)[-1][0]
    out = run(c, w, 120, t0=t0 + DT, until=lambda d: d.state != "turning")
    t, d = out[-1]
    # no search with the dome: straight back to waiting
    assert d.state == "waiting" and d.sound == "sound_lost" and d.why == "lidar sees nobody ahead"
    assert d.v == 0 and d.w == 0
    assert all(x.v == 0 for _, x in out)
    keep = run(c, w, 60, t0=t + DT)                    # the poster keeps "staring": no new call
    assert set(states(keep)) == {"waiting"} and all(x.stare == 0 and x.sound is None for _, x in keep)
    w.frontal = False
    run(c, w, int(LOOK_AWAY_S / DT) + 1, t0=t + 6.1)   # looks away long enough: armed again
    w.frontal = True
    again = run(c, w, 40, t0=t + 6.8, until=lambda x: x.state == "called")
    assert again[-1][1].state == "called"


def test_lidar_sees_a_wall_behind_not_the_person():
    c, w = comer(), World(2.0, 0)
    w.wall = 2.0 * 2                                   # nobody at 2 m (the face's size), a wall at 4 m
    assert face_distance(w.faces(0.0)[0][2], HFOV) - 2.0 < 1e-9
    t0 = called(c, w)[-1][0]
    out = run(c, w, 20, t0=t0 + DT, until=lambda d: d.state != "turning")
    assert out[-1][1].state == "waiting" and out[-1][1].why == "lidar sees nobody ahead"
    assert all(x.v == 0 for _, x in out)
    c, w = comer(), World(2.0, 0)
    w.wall = 2.0 * 1.4                                 # within the margin: confirmed
    t0 = called(c, w)[-1][0]
    out = run(c, w, 20, t0=t0 + DT, until=lambda d: d.state != "turning")
    assert out[-1][1].state == "approaching"


def test_slow_drift_does_not_call():
    c, w = comer(), World(2.0, 0)
    w.drift = 0.03 * HFOV                              # 0.03 of the picture every tick, the same way, for 3 s
    out = run(c, w, 30)
    assert set(states(out)) == {"waiting"} and all(d.stare < 0.5 for _, d in out)


def test_turn_of_150_degrees():
    c, w = comer(), World(2.0, 150, dome_deg=140)
    t0 = called(c, w)[-1][0]
    out = run(c, w, 400, t0=t0 + DT, until=lambda d: d.state != "turning")
    assert out[-1][1].state == "approaching" and abs(w.bearing()) < 10


def test_turn_timeout():
    c, w = comer(), World(2.0, 60, dome_deg=50)
    t0 = called(c, w)[-1][0]
    w.wheels = False                                   # the feet do not turn: the face never comes ahead
    out = run(c, w, 200, t0=t0 + DT, until=lambda d: d.state != "turning")
    t, d = out[-1]
    assert d.state == "lost" and d.sound == "sound_lost" and d.v == 0 and d.w == 0
    limit = TURN_TIMEOUT + 60 / parse_nav("")["max_turn_deg"]          # 8 s + what 60 deg needs at full turn
    assert abs(t - (t0 + DT) - limit) <= 2 * DT                       # turning began the tick after the call


def approach(c, w, steps=300, **kw):
    """Calls R2 and runs until it arrives (or steps run out); returns everything after the call."""
    t0 = called(c, w)[-1][0]
    return run(c, w, steps, t0=t0 + DT, until=lambda d: d.state not in ("turning", "approaching"), **kw)


def test_approach_stops_at_distance():
    c, w = comer(distance=1.0), World(3.0, 0)
    out = approach(c, w)
    d = out[-1][1]
    assert d.state == "arrived" and d.sound == "sound_arrived" and d.v == 0 and d.w == 0
    assert any(x.state == "approaching" and x.v > 0 for _, x in out)
    assert all(x.v >= 0 for _, x in out)
    assert 1.0 - 0.1 <= w.dist() <= 1.0 + NEAR + 0.05
    assert d.distance is not None and abs(d.distance - w.dist()) < 0.1


def test_looking_away_while_coming_keeps_coming():
    c, w = comer(), World(3.0, 0)
    t0 = called(c, w)[-1][0]
    out = run(c, w, 20, t0=t0 + DT)
    assert states(out)[-1] == "approaching"
    w.frontal = False                                  # looks away: still coming
    out = run(c, w, 10, t0=t0 + 2.1)
    assert set(states(out)) == {"approaching"}
    w.visible = False                                  # turned round, no face at all: the lidar still has him
    out = run(c, w, 300, t0=t0 + 3.1, until=lambda d: d.state != "approaching")
    assert out[-1][1].state == "arrived" and w.dist() <= 1.0 + NEAR + 0.05


def test_lost_without_lidar_point():
    c, w = comer(search_s=5), World(3.0, 0)
    t0 = called(c, w)[-1][0]
    run(c, w, 20, t0=t0 + DT)
    w.visible = w.lidar = False                        # gone
    out = run(c, w, 80, t0=t0 + 2.1)
    i = first(out, "lost")
    assert i == 0 and out[0][1].sound == "sound_lost" and out[0][1].v == 0 and out[0][1].w == 0
    lost = [d for _, d in out if d.state == "lost"]
    assert abs(len(lost) * DT - 5) <= 2 * DT
    assert {d.dome for d in lost} == {DOME_SEARCH, -DOME_SEARCH}
    assert all(d.v == 0 and d.w == 0 for d in lost)
    assert out[-1][1].state == "waiting" and out[-1][1].dome == 0


def test_no_recall_without_looking_away():
    c, w = comer(cooldown_s=5, stare_s=2.5), World(1.6, 0)
    out = approach(c, w)
    t = out[-1][0]
    assert out[-1][1].state == "arrived"
    keep = run(c, w, 100, t0=t + DT)                       # keeps staring 10 s: he stays, no new call
    assert set(states(keep)) == {"arrived"} and all(d.sound is None and d.v == 0 and d.w == 0 for _, d in keep)
    w.frontal = False
    away = run(c, w, 6, t0=t + 10.1)                        # looks away 0.6 s (cooldown long passed)
    w.frontal = True
    assert away[-2][1].state == "arrived" and away[-1][1].state == "waiting"
    again = run(c, w, 40, t0=t + 10.7, until=lambda d: d.state == "called")
    assert again[-1][1].state == "called" and abs(again[-1][0] - (t + 10.7) - 2.5) <= 2 * DT


def test_cooldown_after_looking_away():
    c, w = comer(cooldown_s=5), World(1.6, 0)
    t = approach(c, w)[-1][0]
    w.frontal = False
    out = run(c, w, 70, t0=t + DT)                          # looked away at once: waits the cooldown
    i = first(out, "waiting")
    assert abs(out[i][0] - t - 5) <= 2 * DT and all(d.state == "arrived" for _, d in out[:i])


def test_without_frontal_field():
    c, w = comer(), World(2.0, 0)
    w.frontal = None                                    # an old camera firmware: no "frontal" at all
    out = run(c, w, 80)
    assert set(states(out)) == {"waiting"} and all(d.why == "no frontal data" and d.stare == 0 for _, d in out)


def test_sensor_lost_stops():
    c, w = comer(), World(3.0, 0)
    t0 = called(c, w)[-1][0]
    out = run(c, w, 20, t0=t0 + DT)
    assert out[-1][1].state == "approaching" and out[-1][1].v > 0
    out = run(c, w, 5, t0=t0 + 2.1, lost=("tof_front",))
    assert all(d.v == 0 and d.w == 0 and d.state == "approaching" and d.why == "sensor lost" for _, d in out)
    c, w = comer(), World(2.0, 60, dome_deg=50)                      # while turning too
    t0 = called(c, w)[-1][0]
    out = run(c, w, 5, t0=t0 + DT, lost=("tof_front",))
    assert all(d.v == 0 and d.w == 0 and d.state == "turning" and d.why == "sensor lost" for _, d in out)


def test_a_step_on_the_way_names_the_floor_sensor():
    c, w = comer(), World(3.0, 0)
    t0 = called(c, w)[-1][0]
    d = run(c, w, 20, t0=t0 + DT)[-1][1]
    assert d.v > 0 and d.stopped_by is None and "tof_floor" in d.floor
    d = run(c, w, 1, t0=t0 + 2.1, ranges=clear_ranges(tof_floor=None))[-1][1]
    assert d.v == 0 and d.stopped_by["sensor"] == "tof_floor" and d.stopped_by["why"] == "no floor"


def test_one_dropped_detection_is_not_looking_away():
    c, w = comer(cooldown_s=1), World(1.6, 0)
    t = approach(c, w)[-1][0]
    assert c.state == "arrived"
    w.visible = False
    run(c, w, 2, t0=t + DT)                             # 0.2 s without the face: a dropped detection
    w.visible = True
    out = run(c, w, 50, t0=t + 0.3)
    assert set(states(out)) == {"arrived"}


def test_dome_follows_the_dome_tracker_invert():
    """A dome wired the other way (dome tracker invert false): the dome still turns to the face."""
    for invert in (True, False):
        c, w = comer(gains=Gains(invert=invert)), World(2.0, 20)
        w.invert = invert
        out = called(c, w)
        assert abs(w.dome.angle - 20) < 6, invert                        # the dome came onto the face
        assert c.tracker.gains.deadzone == 0.1 and c.tracker.gains.invert == invert
        out = run(c, w, 120, t0=out[-1][0] + DT, until=lambda d: d.state != "turning")
        assert out[-1][1].state == "approaching"


def test_poster_leaves_no_stale_distance():
    c, w = comer(), World(2.0, 0)
    w.lidar = False
    t0 = called(c, w)[-1][0]
    out = run(c, w, 20, t0=t0 + DT, until=lambda d: d.state != "turning")
    assert out[-1][1].state == "waiting" and out[-1][1].distance is None and c.target is None


def test_face_lost_after_the_turn_checks_the_lidar_at_once():
    c, w = comer(), World(2.0, 60, dome_deg=50)
    t0 = called(c, w)[-1][0]
    w.visible = w.lidar = False                       # gone while he turns
    out = run(c, w, 200, t0=t0 + DT, until=lambda d: d.state != "turning")
    t, d = out[-1]
    assert d.state == "waiting" and d.sound == "sound_lost" and d.v == 0 and d.w == 0
    assert d.why == "lost the face and the lidar has nobody there"
    assert t - t0 < TURN_TIMEOUT                                       # long before the turn timeout
    assert abs(w.bearing()) < ALIGN_DOME_DEG + 5                       # it had turned to where he was


def test_no_way_through_while_approaching():
    c, w = comer(search_s=2), World(3.0, 0)
    t0 = called(c, w)[-1][0]
    out = run(c, w, 20, t0=t0 + DT)
    assert out[-1][1].state == "approaching" and out[-1][1].v > 0
    out = run(c, w, int(STUCK_S / DT) + 5, t0=t0 + 2.1, lost=("tof_front",), until=lambda d: d.state != "approaching")
    t, d = out[-1]
    assert d.state == "lost" and d.sound == "sound_lost" and d.why == "no way through" and d.v == 0 and d.w == 0
    assert abs(t - (t0 + 2.1) - STUCK_S) <= 2 * DT
    out = run(c, w, 40, t0=t + DT)                    # he keeps staring: back to waiting, no new call
    assert states(out)[-1] == "waiting" and all(x.state != "called" for _, x in out)
    assert out[-1][1].why == "look away first"


# ---- the rehearsal (Setup -> Cameras): the same stare as Come here, nothing driven
def preview(**over):
    return StarePreview(come_cfg(**over), parse_nav(""), SENSORS, HFOV)


def watch(p, w, steps, t0=0.0):
    return [(t0 + i * DT, p.step(t0 + i * DT, w.faces(t0 + i * DT, i), w.dome.angle)) for i in range(steps)]


def test_preview_counts_the_stare_and_says_called_like_come_here():
    p, w = preview(), World(2.0, 0)
    out = watch(p, w, 40)
    staring = [s for _, s in out if s["state"] == "staring"]
    assert staring and staring[-1]["stare"] > 2.0 and staring[-1]["need"] == 2.5
    i = next(i for i, (_, s) in enumerate(out) if s["state"] == "called")
    assert abs(out[i][0] - 2.5) <= 2 * DT                      # when Come here would have been called
    assert out[i][1]["frontal"] is True and abs(out[i][1]["face_m"] - 2.0) < 0.05
    # it says so for a while, then (the face still staring) asks to look away, as Come here does
    later = watch(p, w, int(CALLED_SHOW_S / DT) + 5, t0=4.0)
    assert later[0][1]["state"] == "called" and later[-1][1]["state"] == "look away"


def test_preview_says_why_not():
    p, w = preview(), World(2.0, 0)
    w.visible = False
    assert watch(p, w, 3)[-1][1]["state"] == "no face"
    p, w = preview(), World(2.0, 0)
    w.frontal = False
    assert watch(p, w, 5)[-1][1]["state"] == "not frontal"
    p, w = preview(), World(6.0, 0)                             # farther than max_call_m (4 m)
    assert watch(p, w, 5)[-1][1]["state"] == "too far"


def test_preview_drives_nothing():
    p = preview()
    s = p.step(0.0, World(2.0, 0).faces(0.0), 0.0)
    assert set(s) == {"state", "stare", "need", "frontal", "face_m"}     # no speed, no dome, no sound


def test_call_goes_to_called_with_that_face():
    """Gestures: a gesture calls R2 straight away, to the face beside the hand, even with a bigger
    face elsewhere and no stare at all."""
    c, w = comer(), World(2.0, 30, dome_deg=25)
    w.frontal = False                                       # not looking at R2: only the gesture calls
    decoy = lambda t: [(t, -40.0, 0.2, False, 0.1, 0.4)]   # bigger, on the other side
    c.call(0.0, w.faces(0.0)[0])
    assert c.state == "called" and c.target == w.faces(0.0)[0][1]
    out = run(c, w, 150, t0=DT, extra=decoy, until=lambda d: d.state not in ("called", "turning"))
    assert out[-1][1].state == "approaching"
    assert any(d.sound == "sound_called" for _, d in out)
    assert abs(w.bearing()) < 10                            # turned to the face beside the hand


def test_call_ignored_unless_waiting():
    c, w = comer(), World(2.0, 30, dome_deg=25)
    c.call(0.0, w.faces(0.0)[0])
    run(c, w, 3, t0=DT)
    assert c.state == "turning"
    target = c.target
    c.call(0.5, (0.5, -50.0, 0.1, True, 0.1, 0.4))
    assert c.state == "turning" and c.target == target


def test_comer_uses_the_bridge_units_and_hands_them_to_its_follower():
    from r2_nav.bridge_units import BridgeUnits
    c = Comer(come_cfg(), parse_nav("max_turn_deg: 34"), SENSORS, HFOV, None)
    c.target = 90.0
    before = c._turn_limit()
    c.units = BridgeUnits(turn_per_radps=60.0)          # 30 / 60 = 0.5 rad/s = 28.6 deg/s, under 34
    assert c._turn_limit() > before
    assert c.follower.units is c.units


def test_come_here_drives_with_the_bridge_units():
    # the Follower made when called (fresh ramps) drives the approach: it must use the calibration too
    from r2_nav.bridge_units import BridgeUnits
    c, w = comer(), World(3.0, 0)
    c.units = BridgeUnits(drive_per_mps=400.0)          # 40 units at 400 per m/s: at most 0.1 m/s
    out = approach(c, w)
    assert c.follower.units is c.units
    moving = [d.v for _, d in out if d.state == "approaching" and d.v > 0]
    assert moving and max(moving) <= parse_nav("")["max_drive_power"] / 400.0 + 1e-9


def test_the_stare_preview_shares_the_units():
    from r2_nav.bridge_units import BridgeUnits
    from r2_nav.come_core import StarePreview
    p = StarePreview(come_cfg(), parse_nav(""), SENSORS, HFOV)
    u = BridgeUnits(turn_per_radps=60.0)
    p.units = u
    assert p.comer.units is u and p.comer.follower.units is u


def test_a_step_seen_in_one_call_is_remembered_in_the_next():
    c = comer()
    face = (0.0, 0.0, FACE_M / (2 * 3.0 * math.tan(math.radians(HFOV / 2))), True, 0.5, 0.4)     # 3 m away
    pose = (0.0, 0.0, 0.0)
    pts = [(3.0, y / 100) for y in range(-20, 21, 4)]
    c.call(0.0, face)
    c.step(0.1, [(0.1, *face[1:])], 0.0, pts, clear_ranges(), pose=pose)
    c.step(0.2, [(0.2, *face[1:])], 0.0, pts, clear_ranges(tof_floor=0.9), pose=pose)
    before = c.follower
    c._go("waiting", 0.3)
    c.call(0.3, face)
    c.step(0.4, [(0.4, *face[1:])], 0.0, pts, clear_ranges(), pose=pose)
    assert c.follower is not before and len(c.follower.edges)
    c.start(1.0)                                          # the mode switched on again: from nothing
    assert not len(c.drops.points(1.0, pose))
