# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Pressing a controller combo from the Pi (Gestures), without ROS: the same steps as the console's
Remote -> Shortcuts (r2_web/www/shortcuts.js stepsFor, padlink.js runShortcut), on the virtual Navs
(/pad/foot, /pad/dome, JSON {"id", "buttons", "x", "y"}; the Mega bridge sends them as ROS:PAD).

  at rest REST_S    the Mega's arbiter only takes the virtual Nav again after a packet at rest
  first   PRE_S     the modifiers alone
  then    HOLD_S    the modifiers and the arrow (or L2) together
  let go  REST_S    everything released, then quiet (the Mega lets go after 300 ms of silence)
  GAP_S             before the next combo (the sketch wants a second without arrows)

Each packet goes out every tick (20 a second) while a press runs, at rest too, like a real Nav.
tick() returns "cut" once when the Mega says the real Nav cut the press ("PAD CUT F|D": /mega/pads
"cut" counts them), so the combo is not counted as done.
Refused: "no pad" (no Mega, or firmware without virtual Navs), "busy" (another page drives the
virtual Navs, or a press is still running), "no controller" (no Nav at all on a slot the combo needs:
the silence after the press would look to the Mega like a controller lost, and it switches the
modes off).
"""

import json

BUTTONS = ("UP", "DOWN", "LEFT", "RIGHT", "CROSS", "CIRCLE", "L1", "L2", "L3", "PS")   # bit order, VirtualPad.h
ARROWS = ("UP", "DOWN", "LEFT", "RIGHT")
OTHER_NAV = ("CROSS", "CIRCLE", "PS", "L3")     # with an arrow these modifiers are on the other Nav
CENTRE = 128
ID = "gestures"                                  # the owner name on /mega/pads
REST_S = 0.1
PRE_S = 0.15                                     # shortcuts.js PRE_MS
HOLD_S = 0.35                                    # shortcuts.js HOLD_MS
GAP_S = 1.2                                      # shortcuts.js GAP_MS


def mask_of(names):
    m = 0
    for n in names:
        m |= 1 << BUTTONS.index(n)
    return m


def steps_for(combo):
    """COMBO -> {"first": {"F": [...], "D": [...]}, "then": {...}}, as shortcuts.js stepsFor."""
    nav, *parts = combo.split("_")
    own = "F" if nav == "FOOT" else "D"
    other = "D" if own == "F" else "F"
    first = {"F": [], "D": []}
    arrow = next((p for p in parts if p in ARROWS), None)
    if arrow is None:                            # PS + L2: PS first, then L2
        first[own].append(parts[0])
        then = {"F": [], "D": []}
        then[own] = list(parts)
        return {"first": first, "then": then}
    for m in (p for p in parts if p != arrow):
        first[other if m in OTHER_NAV else own].append(m)
    then = {"F": list(first["F"]), "D": list(first["D"])}
    then[own].append(arrow)
    return {"first": first, "then": then}


class PadPresser:
    def __init__(self, publish, pads_state):
        """publish(pad "F" | "D", json text); pads_state() -> /mega/pads as a dict (or None)."""
        self.publish = publish
        self.pads_state = pads_state
        self.plan = None             # [(until, {"F": mask, "D": mask})]
        self.start = None
        self.slots = ()              # the Navs this press uses
        self.cuts = {}               # /mega/pads "cut" counts when it began

    def running(self, now):
        return self.start is not None and now - self.start < REST_S + PRE_S + HOLD_S + REST_S + GAP_S

    def press(self, combo, now):
        p = self.pads_state() or {}
        if not p.get("mega") or p.get("supported") is False:
            return "no pad"
        if (p.get("owner") not in (None, ID)) or self.running(now):
            return "busy"
        st = steps_for(combo)
        if any((st["then"][s]) and p.get(s, "none") == "none" for s in ("F", "D")):
            return "no controller"
        t = 0.0
        self.plan = []
        for secs, part in ((REST_S, {"F": [], "D": []}), (PRE_S, st["first"]), (HOLD_S, st["then"]),
                           (REST_S, {"F": [], "D": []})):
            t += secs
            self.plan.append((t, {s: mask_of(part[s]) for s in ("F", "D")}))
        self.start = now
        self.slots = tuple(s for s in ("F", "D") if st["then"][s])
        self.cuts = dict(p.get("cut") or {})
        return "ok"

    def _cut(self):
        now_cuts = (self.pads_state() or {}).get("cut") or {}
        cut = any(now_cuts.get(s, 0) != self.cuts.get(s, 0) for s in self.slots)
        self.cuts = dict(now_cuts)
        return cut

    def tick(self, now):
        """Sends this tick's packets; "cut" once if the real Nav cut the press, else None."""
        if self.plan is None:
            if self.slots and self.running(now) and self._cut():   # the report may come just after
                self.slots = ()
                return "cut"
            return None
        e = now - self.start
        step = next((m for until, m in self.plan if e < until - 1e-9), None)
        if step is None:
            self.plan = None         # done: quiet from now on
        else:
            for s in ("F", "D"):
                self.publish(s, json.dumps({"id": ID, "buttons": step[s], "x": CENTRE, "y": CENTRE}))
        if self.slots and self._cut():
            self.slots = ()
            return "cut"
        return None
