# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Come here, without ROS: someone stares at R2 and he comes to stop in front of them.

States:
  waiting      still; the dome follows one face, calmly (FaceLock). The same face, looking
               straight at the camera (frontal), no farther than max_call_m and staying within
               still_frac of where the stare began, for stare_s s is a call
  called       one tick: sound_called. Also straight from waiting by call() (Gestures: a hand
               gesture instead of the stare), with the face beside the hand locked
  turning      the body turns to the face while the dome keeps it centred; done when the dome is
               back near the front with the face centred. Then the lidar must see somebody ahead at
               about the distance the face's size says; else stop (sound_lost), straight back to
               waiting, and the face must look away before it can call again. Longer than
               TURN_TIMEOUT plus what the angle needs at full turn: lost. The face lost and the
               body already turned to where it was: the lidar checks at once (nobody: as above)
  approaching  Follow a colour's Follower drives to the face (all its safety) and stops `distance`
               m in front: arrived. Losing the face goes on only while the lidar still has
               somebody along that bearing. Held still (v 0) short of `distance` for STUCK_S
               (blocked, a sensor lost): lost, and the face must look away before it can call again
  arrived      still, the dome on the face (sound_arrived). Back to waiting once the face has
               looked away (or gone) for LOOK_AWAY_S and cooldown_s have passed: so he is not
               called again at once
  lost         still (sound_lost), the dome looks around for search_s, then waiting

A face: (t, bearing_deg, size, frontal, cx, cy). bearing_deg from the body's front, + = right (the
dome estimate + the camera's bearing); size, cx, cy fractions of the picture's width / height;
frontal True / False / None (a camera that does not say).
The dome speeds are ShadowMD DM: units, as the dome tracker sends them.
"""

import math
from dataclasses import dataclass, field, replace

from r2_dome_tracker.control import REF_HALF_FOV, DomeTracker, FaceLock, Gains, SoundGate
from r2_nav.follow_core import CONE, NEAR, STALE, Follower, sweep
from r2_nav.bridge_units import BridgeUnits
from r2_nav.nav_core import DROP_HOLD_M, DropMemory, as_points, floor_bands

FACE_M = 0.16               # m: about how wide a face is
ALIGN_DOME_DEG = 6.0        # the turn is done with the dome this near the front ...
ALIGN_ERR = 0.13            # ... and the face this near the picture's centre (dome tracker error)
DEADZONE = 0.1              # the dome tracker's: a bit inside ALIGN_ERR, so the dome rests where the turn can end
TURN_TIMEOUT = 8.0          # s: turning longer than this (plus what the angle needs at full turn) is lost
CONFIRM = (0.6, 1.6)        # the lidar must see somebody ahead within these times the distance the face's size says
LOOK_AWAY_S = 0.5           # s the face must look away (or be gone) to count: not one dropped detection
SOUND_GAP = 3.0             # s: the same sound not twice within this
STUCK_S = 10.0              # s approaching without moving, short of `distance`: no way through, lost
STATES = ("waiting", "called", "turning", "approaching", "arrived", "lost")


def min_size(max_call_m, hfov_deg):
    """A face's size (fraction of the picture's width) at max_call_m: smaller ones are farther."""
    return FACE_M / (2 * max_call_m * math.tan(math.radians(hfov_deg) / 2))


def face_distance(size, hfov_deg):
    """Metres to a face of this size (fraction of the picture's width): the inverse of min_size."""
    return FACE_M / (2 * size * math.tan(math.radians(hfov_deg) / 2))


def _wrap(a):
    return (a + 180.0) % 360.0 - 180.0


@dataclass
class ComeDecision:
    v: float = 0.0
    w: float = 0.0
    dome: int = 0
    state: str = "waiting"
    why: str = ""
    stare: float = 0.0              # s of staring so far
    distance: float | None = None   # m to the face's bearing by the lidar
    sound: str | None = None        # the modes.yaml key of the sound to play (sound_called, ...)
    stopped_by: dict | None = None  # as Decision's (nav_core.stop_cause)
    floor: dict = field(default_factory=dict)


class Comer:
    def __init__(self, come_cfg, nav_cfg, sensors, hfov_deg, gains=None):
        """gains: the dome tracker's (its config, invert too); only the dead zone is Comer's own."""
        self.cfg, self.nav_cfg, self.sensors, self.hfov = come_cfg, nav_cfg, sensors, hfov_deg
        self.lock = FaceLock()
        # the turn ends with the face within ALIGN_ERR: the dome must rest inside that
        self.tracker = DomeTracker(replace(gains or Gains(), deadzone=DEADZONE))
        self.gates = {}
        self._units = BridgeUnits()
        self.drops = DropMemory(hold_m=DROP_HOLD_M)   # the steps down: one for every call while the mode is on
        self.pose = None
        self.start(0.0)

    @property
    def units(self):
        """The bridge's calibration; its Follower uses the same object."""
        return self._units

    @units.setter
    def units(self, u):
        self._units = u
        self.follower.units = u

    def start(self, now):
        """The mode has just been switched on."""
        self.state = "waiting"
        self.lock.reset()
        self.tracker.reset()
        self.drops.clear()
        self.follower = Follower(self._follow_cfg(), self.nav_cfg, self.sensors, self.drops)
        self.follower.units = self._units
        self.stare = 0.0
        self.anchor = None          # (since, bearing, cy) of the face when the stare began: it must stay there
        self.fed_t = None           # the picture time last given to the dome tracker
        self.target = None          # deg, + = right: where the face is (or was) from the body's front
        self.since = now            # when the state began
        self.armed = True           # a stare may call: False after arriving / a lidar miss, until it looks away
        self.away_since = None      # since when the face looks away (or is gone)
        self.turn_limit = TURN_TIMEOUT
        self.stuck_since = None     # approaching: since when v has been 0 short of `distance`
        self.rearm = True           # lost -> waiting arms the stare again (False: look away first)
        self.last_t = None
        self.last_w = 0.0
        self.pending = None         # a sound to give with the next decision (call())

    def call(self, now, face):
        """Called by a gesture: from waiting, straight to called with this face (a Come here face
        tuple) locked, then the usual turning / approaching. Ignored in any other state."""
        if self.state != "waiting":
            return
        self.lock.reset()
        self.lock.bearing, self.lock.last_seen = face[1], now
        self.target = face[1]
        self._go("called", now)
        self.pending = self._sound("sound_called", now)

    def reconfigure(self, come_cfg=None, nav_cfg=None, sensors=None):
        self.cfg = come_cfg or self.cfg
        self.nav_cfg = nav_cfg or self.nav_cfg
        self.sensors = self.sensors if sensors is None else sensors   # {} = every sensor ignored
        self.follower.reconfigure(self._follow_cfg(), self.nav_cfg, self.sensors)

    def _follow_cfg(self):
        c = self.cfg
        f = {"distance": c["distance"], "max_speed": c["max_speed"], "search_s": c["search_s"], "area_ref": None}
        if self.state != "approaching":
            # turning: the Follower only turns to the face (it drives when the person is farther than
            # `distance`, never with an infinite one), with all its safety (sensor lost, no data, room)
            f["distance"] = math.inf
        return f

    def _sound(self, key, now):
        gate = self.gates.setdefault(key, SoundGate(SOUND_GAP))
        return key if gate.ready(now) else None

    def _go(self, state, now):
        self.state, self.since = state, now
        self.stare, self.anchor, self.stuck_since = 0.0, None, None

    def _disarm(self):
        self.armed, self.away_since = False, None

    def _watch_away(self, now, face):
        """Re-arms once the face has looked away (frontal False) or been gone for LOOK_AWAY_S."""
        if face is None or face[3] is False:
            if self.away_since is None:
                self.away_since = now
            if now - self.away_since >= LOOK_AWAY_S - 1e-9:
                self.armed = True
        else:
            self.away_since = None

    # ---- what the camera says
    def _see(self, now, faces, dome_deg, dt):
        """The locked face (or None) and its dome tracker error; feeds the dome tracker and
        keeps self.target up to date (turned with the body while the face is not seen)."""
        fresh = [f for f in faces if now - f[0] <= STALE]
        face, new, _ = self.lock.update(fresh, now)
        if new:
            self.stare, self.anchor = 0.0, None
        err = None
        if face is None:
            self.tracker.no_face()
            if self.target is not None:
                self.target = _wrap(self.target + math.degrees(self.last_w * dt))   # w + = left, bearing + = right
        else:
            err = _wrap(face[1] - dome_deg) / REF_HALF_FOV
            if face[0] != self.fed_t:
                self.tracker.face(err, face[0])
                self.fed_t = face[0]
            self.target = face[1]
        return face, err, fresh

    def _still(self, face):
        """The face's box is within still_frac of the picture of where it was when the stare began
        (sideways by its bearing, so the dome turning does not count as the face moving)."""
        a = self.anchor
        if a is None:
            return True
        dx = _wrap(face[1] - a[1]) / self.hfov
        return math.hypot(dx, face[5] - a[2]) < self.cfg["still_frac"]

    def _marker(self, now, face):
        return {"seen": True, "bearing": -math.radians(self.target), "t": now,
                "area": face[2] ** 2 if face is not None else None}

    def _lidar_ahead(self, scan_xy, face):
        """Somebody ahead where the face is: a lidar point within CONE of the front, at CONFIRM times
        the distance the face's size says."""
        if scan_xy is None or not face[2] or face[2] <= 0:
            return False
        expected = face_distance(face[2], self.hfov)
        p = as_points(scan_xy)
        d = (p[:, 0] ** 2 + p[:, 1] ** 2) ** 0.5
        a = abs((p[:, 1] / d.clip(1e-9)))   # sin of the angle off the front
        ok = (p[:, 0] > 0) & (a <= math.sin(CONE)) & (d >= CONFIRM[0] * expected) & (d <= CONFIRM[1] * expected)
        return bool(ok.any())

    def _turn_limit(self):
        """TURN_TIMEOUT plus what the angle to the face needs at the fastest turn nav.yaml allows."""
        c = self.nav_cfg
        wm = min(c["max_turn_deg"], math.degrees(c["max_turn_power"] / self.units.turn_per_radps))
        return TURN_TIMEOUT + abs(self.target or 0.0) / max(wm, 1e-6)

    def step(self, now, faces, dome_deg, scan_xy, ranges, lost=(), pose=None):
        dt = 0.1 if self.last_t is None else max(0.0, min(0.5, now - self.last_t))
        self.last_t = now
        face, err, fresh = self._see(now, faces, dome_deg, dt)
        self._watch_away(now, face)
        self.pose = pose
        d = getattr(self, "_" + self.state)(now, face, err, fresh, dome_deg, scan_xy, ranges, lost)
        d.state, d.stare = self.state, self.stare
        d.floor = floor_bands(self.sensors)
        if self.pending and not d.sound:
            d.sound, self.pending = self.pending, None
        if self.target is not None:
            d.distance = self.follower.lidar_distance(-math.radians(self.target), scan_xy)
        self.last_w = d.w
        return d

    # ---- the states: each returns this tick's decision (state, stare, distance filled in by step)
    def _waiting(self, now, face, err, fresh, dome_deg, scan_xy, ranges, lost):
        d = ComeDecision(dome=self.tracker.speed(now))
        if fresh and all(f[3] is None for f in fresh):
            self.stare, self.anchor = 0.0, None
            d.why = "no frontal data"
            return d
        if face is None:
            self.stare, self.anchor = 0.0, None
            d.why = "no face"
            return d
        if not self.armed:
            self.stare, self.anchor = 0.0, None
            d.why = "look away first"
            return d
        looking = face[3] is True and face[2] >= min_size(self.cfg["max_call_m"], self.hfov)
        if not (looking and self._still(face)):
            self.stare, self.anchor = 0.0, None        # any break, moving off the anchor too: from zero
        if looking:
            if self.anchor is None:
                self.anchor = (now, face[1], face[5])
            self.stare = now - self.anchor[0]
        if self.stare >= self.cfg["stare_s"]:
            stare = self.stare
            self._go("called", now)
            self.stare = stare
            d.sound = self._sound("sound_called", now)
            d.why = "stared at"
        return d

    def _called(self, now, face, err, fresh, dome_deg, scan_xy, ranges, lost):
        self._go("turning", now)
        self.turn_limit = self._turn_limit()
        self.follower = Follower(self._follow_cfg(), self.nav_cfg, self.sensors, self.drops)   # fresh ramps
        self.follower.units = self._units                                        # same calibration
        return self._turning(now, face, err, fresh, dome_deg, scan_xy, ranges, lost)

    def _drive(self, now, face, scan_xy, ranges, lost):
        """One Follower step towards self.target; the dome stays on the face unless the Follower
        moves it (its side to side when blocked)."""
        fd = self.follower.step(now, self._marker(now, face), scan_xy, ranges, lost, self.pose)
        d = ComeDecision(v=fd.v, w=fd.w, dome=fd.dome or self.tracker.speed(now), stopped_by=fd.stopped_by)
        if fd.state not in ("following", "waiting"):
            d.why = fd.state
        return d, fd

    def _turning(self, now, face, err, fresh, dome_deg, scan_xy, ranges, lost):
        if now - self.since > self.turn_limit + 1e-9:
            return self._lose(now, "turn took too long")
        if face is not None and abs(dome_deg) <= ALIGN_DOME_DEG and abs(err) <= ALIGN_ERR:
            if not self._lidar_ahead(scan_xy, face):
                # a face nobody stands behind (a poster, a screen)
                return self._miss(now, "lidar sees nobody ahead")
            self._go("approaching", now)
            self.follower.reconfigure(follow_cfg=self._follow_cfg())
            return self._approaching(now, face, err, fresh, dome_deg, scan_xy, ranges, lost)
        if (face is None and self.target is not None and abs(self.target) <= ALIGN_DOME_DEG
                and self.follower.lidar_distance(-math.radians(self.target), scan_xy) is None):
            # turned (blind) to where the face was and the lidar has nobody there: no need to wait
            return self._miss(now, "lost the face and the lidar has nobody there")
        return self._drive(now, face, scan_xy, ranges, lost)[0]

    def _miss(self, now, why):
        """Nobody where the face is: stop, back to waiting at once, and it must look away first."""
        self._go("waiting", now)
        self._disarm()
        self.target = None
        return ComeDecision(dome=self.tracker.speed(now), sound=self._sound("sound_lost", now), why=why)

    def _approaching(self, now, face, err, fresh, dome_deg, scan_xy, ranges, lost):
        bearing = -math.radians(self.target)
        if face is None and self.follower.lidar_distance(bearing, scan_xy) is None:
            return self._lose(now, "lost the face and the lidar has nobody there")
        d, fd = self._drive(now, face, scan_xy, ranges, lost)
        dist = self.follower.lidar_distance(bearing, scan_xy)
        if fd.state == "waiting" and fd.v == 0 and dist is not None and dist <= self.cfg["distance"] + NEAR:
            self._go("arrived", now)
            self._disarm()
            return ComeDecision(dome=self.tracker.speed(now), sound=self._sound("sound_arrived", now), why="arrived")
        if d.v == 0 and (dist is None or dist > self.cfg["distance"] + NEAR):
            self.stuck_since = now if self.stuck_since is None else self.stuck_since
            if now - self.stuck_since >= STUCK_S - 1e-9:
                return self._lose(now, "no way through", rearm=False)
        else:
            self.stuck_since = None
        return d

    def _arrived(self, now, face, err, fresh, dome_deg, scan_xy, ranges, lost):
        if self.armed and now - self.since >= self.cfg["cooldown_s"] - 1e-9:
            self._go("waiting", now)
            return self._waiting(now, face, err, fresh, dome_deg, scan_xy, ranges, lost)
        return ComeDecision(dome=self.tracker.speed(now))

    def _lose(self, now, why, rearm=True):
        """rearm False: back in waiting the face must look away before it can call again."""
        self._go("lost", now)
        self.rearm = rearm
        if not rearm:
            self._disarm()
        self.tracker.reset()
        return ComeDecision(dome=sweep(0.0, self.cfg["search_s"]) if self.cfg["search_s"] > 0 else 0,
                            sound=self._sound("sound_lost", now), why=why)

    def _lost(self, now, face, err, fresh, dome_deg, scan_xy, ranges, lost):
        e = now - self.since
        if e < self.cfg["search_s"] - 1e-9:
            return ComeDecision(dome=sweep(e, self.cfg["search_s"]), why="searching")
        self._go("waiting", now)
        self.target = None
        if self.rearm:
            self.armed = True       # whoever called is gone: the next stare may call
        return self._waiting(now, face, err, fresh, dome_deg, scan_xy, ranges, lost)


CALLED_SHOW_S = 3.0         # s the rehearsal keeps saying "called"


class StarePreview:
    """Setup -> Cameras' rehearsal of Come here's call: the very same Comer, only ever in its
    waiting state, fed the come camera's faces; it drives nothing (no feet, no dome, no sound) and
    only says how the stare goes. step() -> {state, stare, need, frontal, face_m}:
      state  "no face" | "no frontal data" (the camera does not say) | "not frontal" | "too far"
             | "staring" (stare s of need so far) | "called" (for CALLED_SHOW_S) | "look away"
             (after a call, as Come here: the face must look away before it can call again)
      frontal / face_m: the nearest face's, as the camera says / by its size (None without a face)."""

    def __init__(self, come_cfg, nav_cfg, sensors, hfov_deg):
        self.comer = Comer(come_cfg, nav_cfg, sensors, hfov_deg)
        self.called_at = None

    @property
    def units(self):
        """The bridge's calibration (its Comer's, and so its Follower's)."""
        return self.comer.units

    @units.setter
    def units(self, u):
        self.comer.units = u

    def reconfigure(self, come_cfg=None, nav_cfg=None, hfov_deg=None):
        self.comer.reconfigure(come_cfg=come_cfg, nav_cfg=nav_cfg)
        if hfov_deg is not None:
            self.comer.hfov = hfov_deg

    def step(self, now, faces, dome_deg):
        c = self.comer
        d = c.step(now, faces, dome_deg, None, {}, ())
        if c.state != "waiting":                # it was called: back to waiting, looking away first
            c.start(now)
            c._disarm()
            self.called_at = now
        fresh = [f for f in faces if now - f[0] <= STALE]
        near = max(fresh, key=lambda f: f[2]) if fresh else None
        out = {"stare": round(c.stare, 2), "need": c.cfg["stare_s"],
               "frontal": None if near is None else near[3],
               "face_m": None if near is None or not near[2] else round(face_distance(near[2], c.hfov), 2)}
        if self.called_at is not None and now - self.called_at < CALLED_SHOW_S:
            state = "called"
        elif d.why in ("no face", "no frontal data"):
            state = d.why
        elif not c.armed:
            state = "look away"
        elif c.stare > 0:
            state = "staring"
        elif near[3] is not True:
            state = "not frontal"
        elif near[2] < min_size(c.cfg["max_call_m"], c.hfov):
            state = "too far"
        else:
            state = "staring"
        out["state"] = state
        return out
