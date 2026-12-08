# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Pressing a controller combo from the Pi (gestures): the console's Shortcuts steps on the virtual Navs."""
import json

from r2_nav.modes import COMBOS
from r2_nav.pad_press import BUTTONS, GAP_S, HOLD_S, PRE_S, REST_S, PadPresser, mask_of, steps_for

READY = {"F": "real", "D": "real", "supported": True, "mega": True, "owner": None, "limit": 20}


def test_steps_match_the_console():
    # the cases of r2_web/test/shortcuts.test.mjs
    assert steps_for("FOOT_UP") == {"first": {"F": [], "D": []}, "then": {"F": ["UP"], "D": []}}
    assert steps_for("DOME_LEFT") == {"first": {"F": [], "D": []}, "then": {"F": [], "D": ["LEFT"]}}
    for m in ("CROSS", "CIRCLE", "PS", "L3"):
        assert steps_for(f"FOOT_DOWN_{m}") == {"first": {"F": [], "D": [m]}, "then": {"F": ["DOWN"], "D": [m]}}
    assert steps_for("FOOT_RIGHT_L1") == {"first": {"F": ["L1"], "D": []}, "then": {"F": ["L1", "RIGHT"], "D": []}}
    assert steps_for("DOME_UP_PS") == {"first": {"F": ["PS"], "D": []}, "then": {"F": ["PS"], "D": ["UP"]}}
    assert steps_for("DOME_LEFT_L3") == {"first": {"F": ["L3"], "D": []}, "then": {"F": ["L3"], "D": ["LEFT"]}}
    assert steps_for("DOME_UP_L1") == {"first": {"F": [], "D": ["L1"]}, "then": {"F": [], "D": ["L1", "UP"]}}
    assert steps_for("DOME_DOWN_L2_CROSS") == {"first": {"F": ["CROSS"], "D": ["L2"]},
                                               "then": {"F": ["CROSS"], "D": ["L2", "DOWN"]}}
    assert steps_for("FOOT_PS_L2") == {"first": {"F": ["PS"], "D": []}, "then": {"F": ["PS", "L2"], "D": []}}
    for c in COMBOS:
        st = steps_for(c)["then"]
        assert st["F"] or st["D"], c


def test_mask_bits_as_the_mega_reads_them():
    assert BUTTONS == ("UP", "DOWN", "LEFT", "RIGHT", "CROSS", "CIRCLE", "L1", "L2", "L3", "PS")
    assert mask_of([]) == 0 and mask_of(["UP"]) == 1 and mask_of(["PS", "L2"]) == (1 << 9) | (1 << 7)


class Wire:
    def __init__(self):
        self.sent = []          # (t, pad, dict)
        self.t = 0.0

    def publish(self, pad, data):
        self.sent.append((self.t, pad, json.loads(data)))


def drive(p, wire, t0, secs, dt=0.05):
    for i in range(int(round(secs / dt)) + 1):
        wire.t = t0 + i * dt
        p.tick(wire.t)


def test_press_sequence_and_release():
    wire = Wire()
    p = PadPresser(wire.publish, lambda: READY)
    assert p.press("DOME_DOWN_L2_CROSS", 0.0) == "ok"
    drive(p, wire, 0.0, 2.0)
    assert all(m["id"] == "gestures" and m["x"] == 128 and m["y"] == 128 for _, _, m in wire.sent)

    def masks(pad):
        out = []
        for _, q, m in wire.sent:
            if q == pad and (not out or out[-1] != m["buttons"]):
                out.append(m["buttons"])
        return out
    # at rest first (the Mega's arbiter wants it after a real Nav), then the modifiers, then all, then let go
    assert masks("D") == [0, mask_of(["L2"]), mask_of(["L2", "DOWN"]), 0]
    assert masks("F") == [0, mask_of(["CROSS"]), 0]
    t_then = min(t for t, q, m in wire.sent if q == "D" and m["buttons"] == mask_of(["L2", "DOWN"]))
    t_rel = max(t for t, q, m in wire.sent if q == "D" and m["buttons"] == mask_of(["L2", "DOWN"]))
    assert abs(t_then - (REST_S + PRE_S)) < 0.051 and abs(t_rel - t_then - HOLD_S) < 0.051 + 0.05
    last = max(t for t, _, _ in wire.sent)
    assert last < REST_S + PRE_S + HOLD_S + 0.5            # then quiet: no packets for ever
    # sent 20 times a second while pressing (the Mega lets go after 300 ms of silence)
    ts = sorted({t for t, q, _ in wire.sent if q == "D"})
    assert max(b - a for a, b in zip(ts, ts[1:])) <= 0.051


def test_one_combo_at_a_time():
    wire = Wire()
    p = PadPresser(wire.publish, lambda: READY)
    assert p.press("FOOT_UP", 0.0) == "ok"
    assert p.press("FOOT_DOWN", 0.2) == "busy"
    drive(p, wire, 0.0, REST_S + PRE_S + HOLD_S + GAP_S + 0.1)
    assert p.press("FOOT_DOWN", wire.t) == "ok"


def test_busy_pad_is_reported_not_pressed():
    wire = Wire()
    p = PadPresser(wire.publish, lambda: dict(READY, owner="a1b2c3"))   # the console's Remote drives
    assert p.press("FOOT_UP", 0.0) == "busy"
    drive(p, wire, 0.0, 1.0)
    assert wire.sent == []


def test_no_virtual_pad_firmware():
    wire = Wire()
    for state in (dict(READY, supported=False), dict(READY, mega=False), None):
        p = PadPresser(wire.publish, lambda s=state: s)
        assert p.press("FOOT_UP", 0.0) == "no pad"
        drive(p, wire, 0.0, 1.0)
    assert wire.sent == []


def test_no_controller_on_the_slot_is_refused():
    """No Nav (real or the console's) on a slot the combo needs: pressing and then going quiet would
    look like a controller lost to the Mega (it switches the modes off)."""
    wire = Wire()
    p = PadPresser(wire.publish, lambda: dict(READY, D="none"))
    assert p.press("DOME_UP", 0.0) == "no controller"
    assert p.press("FOOT_UP", 0.0) == "ok"                 # the foot Nav is there


def test_a_press_the_real_nav_cut_is_reported_once():
    pads = dict(READY, cut={"F": 0, "D": 3})       # D was cut before: not this press
    wire = Wire()
    p = PadPresser(wire.publish, lambda: pads)
    assert p.press("DOME_UP", 0.0) == "ok"
    res = []
    for i in range(40):
        wire.t = i * 0.05
        if i == 5:
            pads["cut"] = {"F": 0, "D": 4}        # the Mega: PAD CUT D
        res.append(p.tick(wire.t))
    assert res.count("cut") == 1 and set(res) == {None, "cut"}


def test_a_cut_on_a_nav_the_combo_does_not_use_is_not_its_cut():
    pads = dict(READY, cut={"F": 0, "D": 0})
    wire = Wire()
    p = PadPresser(wire.publish, lambda: pads)
    assert p.press("DOME_UP", 0.0) == "ok"
    pads["cut"] = {"F": 1, "D": 0}
    assert all(p.tick(i * 0.05) is None for i in range(40))


def test_old_bridge_without_cut_counters():
    wire = Wire()
    p = PadPresser(wire.publish, lambda: READY)
    assert p.press("DOME_UP", 0.0) == "ok"
    assert all(p.tick(i * 0.05) is None for i in range(40))
