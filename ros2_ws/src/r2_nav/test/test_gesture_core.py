# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Gestures (gesture_core.GestureWatch): a gesture held hold_s fires its action once."""
from r2_nav.gesture_core import GAP_S, LOWER_S, MIN_SCORE, GestureWatch
from r2_nav.modes import parse_modes

DT = 0.1


def cfg(**over):
    c = parse_modes("")["gestures"]
    c["map"] = {"call": "come", "like": "md:S1:$12", "ok": "combo:DOME_UP"}
    c.update(over)
    return c


def face(t, cx=0.5, bearing=0.0):
    return (t, bearing, 0.1, True, cx, 0.4)


def hand(t, gesture, cx=0.4, score=0.9):
    return (t, cx, 0.4, 0.08, gesture, score)


def watch(**over):
    w = GestureWatch(cfg(**over))
    w.reset(0.0, armed=True)
    return w


def run(w, t0, secs, gesture, faces=None, cx=0.4, score=0.9):
    """Steps every DT for secs with that gesture (None: no hand); returns the outputs."""
    out = []
    n = int(round(secs / DT))
    for i in range(n):
        t = t0 + i * DT
        hands = [] if gesture is None else [hand(t, gesture, cx, score)]
        fs = [face(t)] if faces is None else faces(t)
        out.append(w.step(t, hands, fs))
    return out


def fires(out):
    return [o["fire"] for o in out if o["fire"]]


def test_fires_once_after_hold_s():
    w = watch()
    out = run(w, 0.0, 3.0, "like")
    f = fires(out)
    assert len(f) == 1
    assert f[0]["gesture"] == "like" and f[0]["action"] == "md" and f[0]["arg"] == "S1:$12"
    i = next(i for i, o in enumerate(out) if o["fire"])
    assert abs(i * DT - 0.7) <= DT + 1e-9                 # after hold_s, not before
    assert out[i - 1]["state"] == "holding" and out[i]["state"] == "fired"
    assert out[-1]["state"] in ("lower your hand", "cooldown")


def test_lower_and_repeat():
    w = watch()
    a = run(w, 0.0, 1.0, "like")
    b = run(w, 1.0, 1.2, None)                            # hand down >= LOWER_S
    c = run(w, 2.2, 2.0, "like")
    assert len(fires(a)) == 1 and not fires(b)
    f = [i for i, o in enumerate(c) if o["fire"]]
    assert len(f) == 1
    assert 2.2 + f[0] * DT >= 0.7 + 2.0 - 1e-9            # not within cooldown_s of the first


def test_change_gesture_counts_anew():
    w = watch(cooldown_s=0.0)
    a = run(w, 0.0, 1.0, "like")
    b = run(w, 1.0, 1.0, "ok")
    assert [f["gesture"] for f in fires(a) + fires(b)] == ["like", "ok"]
    assert fires(b)[0]["action"] == "combo" and fires(b)[0]["arg"] == "DOME_UP"


def test_flicker_does_not_break_the_hold():
    w = watch()
    out = []
    for i in range(12):
        t = i * DT
        hands = [] if i in (3, 4) else [hand(t, "like")]  # 0.2 s missing <= GAP_S
        out.append(w.step(t, hands, [face(t)]))
    assert len(fires(out)) == 1
    assert GAP_S >= 0.2


def test_no_face_no_gesture():
    w = watch()
    out = run(w, 0.0, 2.0, "like", faces=lambda t: [])
    assert not fires(out)
    assert all(o["state"] == "no face" for o in out)


def test_held_at_start_needs_a_new_gesture():
    w = GestureWatch(cfg())
    w.reset(0.0, armed=False)                             # the mode was just switched on / Come here came back
    a = run(w, 0.0, 2.0, "like")
    assert not fires(a) and a[-1]["state"] == "lower your hand"
    b = run(w, 2.0, 1.2, None)
    c = run(w, 3.2, 1.0, "like")
    assert len(fires(c)) == 1


def test_not_armed_and_no_hand_then_a_hand_fires():
    w = GestureWatch(cfg())
    w.reset(0.0, armed=False)
    run(w, 0.0, 1.2, None)
    assert len(fires(run(w, 1.2, 1.0, "like"))) == 1


def test_come_goes_to_the_face_beside_the_hand():
    w = watch()
    two = lambda t: [(t, -20.0, 0.12, True, 0.2, 0.4), (t, 15.0, 0.08, True, 0.75, 0.4)]   # the first is bigger
    out = run(w, 0.0, 1.0, "call", faces=two, cx=0.85)
    f = fires(out)
    assert len(f) == 1 and f[0]["action"] == "come"
    assert f[0]["face"][1] == 15.0                        # the second face, beside the hand


def test_low_score_ignored():
    w = watch()
    out = run(w, 0.0, 2.0, "like", score=MIN_SCORE - 0.05)
    assert not fires(out) and out[-1]["state"] == "no hand"


def test_unmapped_gesture_does_not_fire():
    w = watch()
    out = run(w, 0.0, 2.0, "two")
    assert not fires(out)


def test_no_gesture_class_is_no_hand():
    w = watch()
    out = run(w, 0.0, 2.0, "no_gesture")
    assert not fires(out) and out[-1]["state"] == "no hand"


def test_state_fields():
    w = watch()
    o = run(w, 0.0, 0.4, "like")[-1]
    assert o["state"] == "holding" and o["gesture"] == "like"
    assert abs(o["held"] - 0.3) < 1e-6 and o["need"] == 0.7 and o["fire"] is None


def test_a_short_dropout_does_not_fire_again():
    """The camera's WiFi can stall for half a second with the hand still up: that is not lowering it."""
    w = watch(cooldown_s=0.0)
    a = run(w, 0.0, 1.0, "like")
    b = run(w, 1.0, 0.5, None)
    c = run(w, 1.5, 2.0, "like")
    assert len(fires(a)) == 1 and not fires(b) and not fires(c)
    assert c[-1]["state"] == "lower your hand"
    assert GAP_S < 0.5 < LOWER_S


def test_camera_late_held_gesture_still_needs_lowering():
    """Final review I1: the camera starts sending hands 1.5 s after the mode is switched on (detect=3
    and the model load); until then nothing is 'lowered'. A gesture held all along must not fire."""
    w = GestureWatch(cfg())
    w.reset(0.0, armed=False)
    out = []
    for i in range(15):                                   # 1.5 s with the camera not in gestures yet
        t = i * DT
        out.append(w.step(t, [], [face(t)], live=False))
    assert out[-1]["state"] == "waiting for the camera"
    a = run(w, 1.5, 2.0, "like")
    assert not fires(a) and a[-1]["state"] == "lower your hand"


def test_face_lost_is_not_a_lowered_hand():
    """Final review I1: the face drops out for 2 s while the hand stays up: not lowered."""
    w = watch(cooldown_s=0.0)
    a = run(w, 0.0, 1.0, "like")
    b = run(w, 1.0, 2.0, "like", faces=lambda t: [])
    c = run(w, 3.0, 2.0, "like")
    assert len(fires(a)) == 1 and not fires(b) and not fires(c)


def test_fire_on_a_dropout_tick_keeps_the_face_beside_the_hand():
    """Final review I2: hold_s is reached on a tick the hand was missed: still the face beside it."""
    w = watch()
    two = [(0, -20.0, 0.12, True, 0.45, 0.4), (0, 15.0, 0.08, True, 0.85, 0.4)]   # the first nearer the centre
    fired = []
    for i in range(12):
        t = i * DT
        fs = [(t,) + f[1:] for f in two]
        hands = [] if i == 7 else [hand(t, "call", cx=0.95)]   # 0.7 s lands on the missed frame
        o = w.step(t, hands, fs)
        if o["fire"]:
            fired.append((i, o["fire"]))
    assert fired and fired[0][1]["face"][1] == 15.0


def test_why_clears_when_a_new_gesture_is_held():
    from r2_nav.gesture_core import next_why
    assert next_why("pad busy", "lower your hand") == "pad busy"
    assert next_why("pad busy", "holding") == ""
    assert next_why("pad busy", "no hand") == "pad busy"


def test_nearest_face_counts_in_pixels_not_fractions():
    # a 4:3 picture: 0.25 of the height is 0.19 of the width, nearer than 0.22 of the width
    w = watch()
    hands = lambda t: [(t, 0.5, 0.5, 0.08, "call", 0.9)]
    faces = lambda t: [(t, -10.0, 0.1, True, 0.5, 0.75), (t, 10.0, 0.1, True, 0.72, 0.5)]
    f = None
    for i in range(12):
        t = i * DT
        out = w.step(t, hands(t), faces(t), aspect=0.75)
        f = f or out["fire"]
    assert f is not None and f["face"][1] == -10.0


def test_another_hand_starts_the_hold_again():
    # one person holds ok, steps out; another shows ok far away: the hold does not carry over
    w = watch()
    out = run(w, 0.0, 0.5, "ok", cx=0.2)
    assert out[-1]["state"] == "holding"
    out = run(w, 0.5, 0.4, "ok", cx=0.8)
    assert not fires(out) and out[-1]["held"] < 0.5
    out = run(w, 0.9, 0.5, "ok", cx=0.8)
    assert len(fires(out)) == 1


def test_coming_state_while_come_here_drives():
    from r2_nav.gesture_core import coming
    out = coming(cfg())
    assert out["state"] == "come here" and out["gesture"] is None and out["fire"] is None
