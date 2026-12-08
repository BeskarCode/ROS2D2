# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Gestures, without ROS: a hand gesture held hold_s fires its action once (modes.yaml gestures).

The dome camera, in its gestures search, sends the faces and the hands beside the biggest face with
their gesture (HaGRID: one two three four five like dislike ok call). GestureWatch decides:

  waiting for the camera  no hands message yet (the camera is still switching to gestures, or it
                   rebooted into faces): nothing counts, and nothing counts as lowered either
  no face          nobody in front of R2: no gesture counts (the camera does not look for hands then);
                   not seeing the hand is not lowering it
  no hand          no hand with a known gesture at MIN_SCORE or more
  holding          the same gesture for `held` of `need` (= hold_s) s; a frame or two without it
                   (up to GAP_S) does not break the hold; the same gesture from a hand far from the
                   last one (JUMP hand widths: someone else) starts the hold again
  fired            this tick: `fire` = {gesture, action, arg, face}, the face nearest the hand (for
                   Come here); a gesture with no action (none, or not in the map) never fires
  lower your hand  the gesture that fired (or the one held when the watch started not armed) is
                   still there: lower the hand (LOWER_S) or change gesture to fire again
  cooldown         cooldown_s after a fire, nothing fires
  come here        (coming(), not step) Come here, called by a gesture, is driving

A hand: (t, cx, cy, w, gesture, gscore), cx, cy, w fractions of the picture. A face: as Come here
gets them, (t, bearing_deg, size, frontal, cx, cy). Distances between them are measured in the
picture's widths: step's `aspect` (height / width) turns a height fraction into a width one.
"""

from r2_nav.modes import GESTURES, parse_action

MIN_SCORE = 0.6     # the classifier's score below this counts as no gesture
GAP_S = 0.3         # s a gesture may drop out without breaking the hold
LOWER_S = 1.0       # s without the hand to count as lowered (the camera's WiFi can stall for half a second)
STALE_S = 0.5       # s: hands and faces older than this are not in front of R2 any more
JUMP = 2.0          # hand widths: a hand this far from the last one is another hand
_ANY = object()     # reset(armed=False): whatever gesture is held now must not fire


class GestureWatch:
    def __init__(self, cfg):
        self.cfg = cfg
        self.reset(0.0)

    def reconfigure(self, cfg):
        self.cfg = cfg

    def reset(self, now, armed=False):
        """The mode has just been switched on, or Come here came back. armed False: a gesture held
        right now must be lowered (or changed) before it can fire."""
        self.gesture = None          # the gesture being held
        self.since = None            # since when
        self.last_seen = now         # when it (or, not armed, any hand) was last seen
        self.fired = None if armed else _ANY   # the gesture that already fired: not again until lowered
        self.fired_at = None
        self.hand_xy = (0.5, 0.5)    # where the held hand was last seen: the face beside it is the one
        self.hand_w = None           # its width (None: no hand seen since the reset)

    def _hand(self, now, hands):
        ok = [h for h in hands if now - h[0] <= STALE_S and h[4] in GESTURES and h[5] >= MIN_SCORE]
        return max(ok, key=lambda h: h[5]) if ok else None

    def _action(self, gesture):
        try:
            kind, arg = parse_action(self.cfg.get("map", {}).get(gesture, "none"))
        except ValueError:
            return "none", None
        return kind, arg

    def step(self, now, hands, faces, live=True, aspect=1.0):
        """live False: the camera is not sending hands (not in its gestures search yet). aspect: the
        picture's height / width."""
        def dist(a, b):
            return ((a[0] - b[0]) ** 2 + ((a[1] - b[1]) * aspect) ** 2) ** 0.5

        fresh = [f for f in faces if now - f[0] <= STALE_S]
        if not live or not fresh:
            # nothing can be seen: no hold, but not "lowered" either (it may still be up)
            self.gesture, self.since, self.last_seen = None, None, now
            out = {"state": "waiting for the camera" if not live else "no face", "gesture": None,
                   "held": 0.0, "need": self.cfg["hold_s"], "fire": None}
            return out
        hand = self._hand(now, hands)
        g = hand[4] if hand else None
        jumped = (hand is not None and self.hand_w is not None
                  and dist((hand[1], hand[2]), self.hand_xy) > JUMP * max(hand[3], self.hand_w))
        if hand:
            self.hand_xy, self.hand_w = (hand[1], hand[2]), hand[3]
        if g is None:
            if now - self.last_seen > GAP_S + 1e-9:     # gone: the hold starts again from zero
                self.gesture, self.since = None, None
            if now - self.last_seen > LOWER_S + 1e-9:   # lowered: it may fire again
                self.fired = None
        else:
            if self.fired is _ANY:
                self.fired = g
            if g != self.gesture:
                if self.fired is not None and g != self.fired:
                    self.fired = None                  # changing gesture counts anew
                self.gesture, self.since = g, now
            elif jumped:
                self.since = now                       # someone else's hand: the hold starts again
            self.last_seen = now
        held = 0.0 if self.since is None else now - self.since
        out = {"state": "", "gesture": self.gesture, "held": round(held, 3), "need": self.cfg["hold_s"],
               "fire": None}
        if self.gesture is None:
            out["state"] = "no hand"
        elif self.fired is not None and self.gesture == self.fired:
            out["state"] = "lower your hand"
        elif self.fired_at is not None and now - self.fired_at < self.cfg["cooldown_s"] - 1e-9:
            out["state"] = "cooldown"
        elif held < self.cfg["hold_s"] - 1e-9:
            out["state"] = "holding"
        else:
            kind, arg = self._action(self.gesture)
            if kind == "none":
                out["state"] = "not mapped"
            else:
                hx, hy = self.hand_xy
                near = min(fresh, key=lambda f: dist((f[4], f[5]), (hx, hy)))
                out["state"] = "fired"
                out["fire"] = {"gesture": self.gesture, "action": kind, "arg": arg, "face": near}
                self.fired, self.fired_at = self.gesture, now
        return out


def coming(cfg):
    """/gestures/state while Come here, called by a gesture, drives (GestureWatch does not run)."""
    return {"state": "come here", "gesture": None, "held": 0.0, "need": cfg["hold_s"], "fire": None}


def next_why(why, state):
    """Why the last action was not done stays on screen until a new gesture is being held."""
    return "" if state == "holding" else why


def state_json(out, last="", why="", camera=None):
    """/gestures/state: GestureWatch.step's output without the fire, plus the last action done
    ("ok -> combo:DOME_UP"), why one was not done ("pad busy") and the camera it watches."""
    import json
    return json.dumps({"state": out["state"], "gesture": out["gesture"], "held": out["held"],
                       "need": out["need"], "last": last, "why": why, "camera": camera})
