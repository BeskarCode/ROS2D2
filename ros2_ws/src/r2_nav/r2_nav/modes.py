# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""modes.yaml: the controller combination that starts each mode and the mode's settings.

The Mega only knows the combo -> mode table (the Mega bridge sends it with ROS:BIND:); the rest
(sounds, the follow-a-colour settings) stay on the Pi. The 61 combo names are the firmware's
ROS_COMBO_NAMES, in the same order. DOME_PS_L2 is face tracking and is not a combo here.
"""

import copy
import math
import os

import yaml

from r2_nav.sound import SOUND

USER_MODES = os.path.expanduser("~/.config/ros2d2/modes.yaml")
# the firmware's order: ... MODE_COME, MODE_GESTURES, MODE_EXPLORE
MODES = ("goto", "forward", "patrol", "follow", "free", "come", "gestures", "explore")
# Hand gestures the dome camera recognises (HaGRID names, hand_gesture_recognition); no_gesture is never mapped
GESTURES = ("one", "two", "three", "four", "five", "like", "dislike", "ok", "call")
_DIRS = ("UP", "DOWN", "LEFT", "RIGHT")
COMBOS = (("FOOT_PS_L2",)
          + tuple(f"FOOT_{d}{s}" for d in _DIRS for s in ("", "_CROSS", "_CIRCLE", "_L1", "_PS", "_L3"))
          + tuple(f"DOME_{d}{s}" for d in _DIRS
                  for s in ("", "_CROSS", "_CIRCLE", "_L1", "_PS", "_L3", "_L2", "_L2_CROSS", "_L2_CIRCLE")))
# padawan360 (our fork with ROS2D2): a trigger held and the d-pad, the firmware's ROS_COMBO_NAMES there
PADAWAN_COMBOS = ("R2_UP", "R2_RIGHT", "R2_DOWN", "R2_LEFT", "L2_UP", "L2_RIGHT", "L2_DOWN", "L2_LEFT")


def combos_of(firmware):
    """The combinations a Mega knows: padawan360's, or ShadowMD's (also while it is not known yet)."""
    return PADAWAN_COMBOS if firmware == "padawan360" else COMBOS


_COMMON = {"combo": None, "sound_on": "", "sound_off": ""}
DEFAULTS = {
    "goto": dict(_COMMON, combo="FOOT_PS_L2"),
    "forward": dict(_COMMON),
    "patrol": dict(_COMMON),
    "free": dict(_COMMON),
    "come": dict(_COMMON, sound_on="S1:$12", sound_off="S1:$13", sound_lost="S1:$22", sound_called="S1:$12",
                 sound_arrived="S1:$13", camera="cam1", stare_s=2.5, cooldown_s=5, max_call_m=4.0, distance=1.0,
                 max_speed=0.3, search_s=5, still_frac=0.04, frontal_tol=0.25),
    "follow": dict(_COMMON, sound_on="S1:$12", sound_off="S1:$13", sound_lost="S1:$22", camera="cam1",
                   color=None, hue_tol=12, light_tol=70, area_ref=None, distance=1.5, max_speed=0.3,
                   search_s=5),
    # a gesture held hold_s fires its action once: none, come (Come here), combo:<COMBO> (pressed on
    # the virtual Navs), md:<text> (sent to the Mega as is). No other movement: see parse_modes.
    "gestures": dict(_COMMON, sound_recognized="", camera="cam1", hold_s=0.7, cooldown_s=2.0,
                     map={"call": "come"}),
    "explore": dict(_COMMON),                       # its settings are nav.yaml's explore block
}
FOLLOW_RANGES = {"hue_tol": (2, 40), "light_tol": (10, 120), "distance": (0.8, 4), "max_speed": (0.05, 0.4),
                 "search_s": (0, 20)}
COME_RANGES = {"stare_s": (1, 6), "cooldown_s": (0, 30), "max_call_m": (1, 4), "distance": (0.6, 2.5),
               "max_speed": (0.05, 0.35), "search_s": (0, 20), "still_frac": (0.01, 0.15),
               "frontal_tol": (0.05, 0.5)}
GESTURE_RANGES = {"hold_s": (0.3, 3.0), "cooldown_s": (0.0, 10.0)}
_COLOR_MAX = {"h": 179, "s": 255, "v": 255}
_SOUNDS = ("sound_on", "sound_off", "sound_lost", "sound_called", "sound_arrived", "sound_recognized")


class ModesConfigError(ValueError):
    pass


def _number(v):
    return not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(v)


def parse_action(text):
    """A gesture's action -> ("none" | "come" | "combo" | "md", arg or None). Raises ModesConfigError."""
    if not isinstance(text, str):
        raise ModesConfigError("must be none, come, combo:<COMBO> or md:<MarcDuino command>")
    if text in ("none", "come"):
        return text, None
    kind, _, arg = text.partition(":")
    if kind == "combo":
        if arg == "DOME_PS_L2":
            raise ModesConfigError("DOME_PS_L2 is face tracking, it cannot be pressed")
        if arg not in COMBOS:
            raise ModesConfigError(f"unknown combo {arg!r}")
        return "combo", arg
    if kind == "md":
        if not SOUND.match(arg):   # the Mega bridge passes only these (command_prefixes)
            raise ModesConfigError("md: needs a Mega command starting MD:, S1: or S3: (up to 20"
                                   " characters), like md:S1:$12")
        return "md", arg
    raise ModesConfigError(f"{text!r}: must be none, come, combo:<COMBO> or md:<MarcDuino command>")


def parse_modes(text):
    """modes.yaml -> {mode: settings} with the defaults filled in. Raises ModesConfigError naming the key."""
    try:
        raw = yaml.safe_load(text) or {}
    except yaml.YAMLError as e:
        raise ModesConfigError(f"YAML: {e}") from None
    if not isinstance(raw, dict):
        raise ModesConfigError("modes.yaml must be a list of mode: settings")
    cfg = copy.deepcopy(DEFAULTS)
    for mode, block in raw.items():
        if mode not in MODES:
            raise ModesConfigError(f"{mode}: unknown mode")
        if block is None:
            continue
        if not isinstance(block, dict):
            raise ModesConfigError(f"{mode}: must be a block of key: value")
        for k, v in block.items():
            if k not in DEFAULTS[mode]:
                raise ModesConfigError(f"{mode}.{k}: unknown setting")
            cfg[mode][k] = v
    seen = {}
    for mode in MODES:
        c = cfg[mode]
        combo = c["combo"]
        if combo is not None:
            if combo == "DOME_PS_L2":
                raise ModesConfigError(f"{mode}.combo: DOME_PS_L2 is face tracking, it cannot be assigned")
            if combo not in COMBOS and combo not in PADAWAN_COMBOS:
                raise ModesConfigError(f"{mode}.combo: unknown combo {combo!r}")
            if combo in seen:
                raise ModesConfigError(f"{mode}.combo: {combo} is already used by {seen[combo]}")
            seen[combo] = mode
        for k in _SOUNDS:
            if k in c:
                if c[k] is None:
                    c[k] = ""
                if not isinstance(c[k], str) or (c[k] and not SOUND.match(c[k])):
                    raise ModesConfigError(f"{mode}.{k}: must be empty or a command like S1:$12")
    g = cfg["gestures"]
    for k, (lo, hi) in GESTURE_RANGES.items():
        if not _number(g[k]) or not lo <= g[k] <= hi:
            raise ModesConfigError(f"gestures.{k}: must be a number from {lo} to {hi}")
    if not isinstance(g["camera"], str) or not g["camera"]:
        raise ModesConfigError("gestures.camera: must be a camera name")
    if g["map"] is None:
        g["map"] = {}
    if not isinstance(g["map"], dict):
        raise ModesConfigError("gestures.map: must be a block of gesture: action")
    for gesture, action in g["map"].items():
        if gesture not in GESTURES:
            raise ModesConfigError(f"gestures.map.{gesture}: unknown gesture (one of {', '.join(GESTURES)};"
                                   " no_gesture is never mapped)")
        try:
            kind, arg = parse_action(action)
        except ModesConfigError as e:
            raise ModesConfigError(f"gestures.map.{gesture}: {e}") from None
        if kind == "combo" and seen.get(arg) == "gestures":
            raise ModesConfigError(f"gestures.map.{gesture}: {arg} is the gestures mode's own combo:"
                                   " pressing it would switch gestures off")
        # no movement from gestures except come: a combo that starts another mode would drive the feet
        if kind == "combo" and seen.get(arg, "gestures") != "gestures":
            raise ModesConfigError(f"gestures.map.{gesture}: {arg} starts the {seen[arg]} mode, which drives"
                                   " R2; gestures may only move R2 with come")
    co = cfg["come"]
    for k, (lo, hi) in COME_RANGES.items():
        if not _number(co[k]) or not lo <= co[k] <= hi:
            raise ModesConfigError(f"come.{k}: must be a number from {lo} to {hi}")
    if not isinstance(co["camera"], str) or not co["camera"]:
        raise ModesConfigError("come.camera: must be a camera name")
    f = cfg["follow"]
    for k, (lo, hi) in FOLLOW_RANGES.items():
        if not _number(f[k]) or not lo <= f[k] <= hi:
            raise ModesConfigError(f"follow.{k}: must be a number from {lo} to {hi}")
    if not isinstance(f["camera"], str) or not f["camera"]:
        raise ModesConfigError("follow.camera: must be a camera name")
    if f["color"] is not None:
        c = f["color"]
        if (not isinstance(c, dict) or set(c) != set(_COLOR_MAX)
                or not all(_number(c[k]) and 0 <= c[k] <= _COLOR_MAX[k] for k in _COLOR_MAX)):
            raise ModesConfigError("follow.color: must be null or {h: 0-179, s: 0-255, v: 0-255}")
        f["color"] = {k: int(c[k]) for k in _COLOR_MAX}
    if f["area_ref"] is not None and (not _number(f["area_ref"]) or not 0 < f["area_ref"] <= 1):
        raise ModesConfigError("follow.area_ref: must be null or a fraction above 0 up to 1")
    return cfg


def load_modes(path):
    with open(path, encoding="utf-8") as f:
        return parse_modes(f.read())


def bindings(cfg):
    """{combo: mode} for the modes that have a combo."""
    return {cfg[m]["combo"]: m for m in MODES if cfg[m]["combo"] is not None}


def modes_path(default):
    """~/.config/ros2d2/modes.yaml wins over the installed one (same pattern as nav.yaml)."""
    return USER_MODES if os.path.isfile(USER_MODES) else default


FOLLOW_NODE_MODES = ("follow", "come", "gestures")  # the modes the follow node runs


def drives_in(mode, mine):
    """Does the node of mode `mine` move the droid when /r2/mode says `mode`? None = the mode has
    not arrived (an old bridge never sends it): the navigator then counts as goto, as before."""
    if mode is None:
        return mine == "goto"
    if mine == "follow":                  # the follow node drives follow, come and gestures
        return mode in FOLLOW_NODE_MODES
    return mode == mine


NAV_MODES = ("goto", "forward", "patrol", "free")   # the modes the navigator drives (follow has its own node)
WANDER_MODES = ("patrol", "free")                  # the wander node chooses where they go


def nav_mode(mode):
    """Which of NAV_MODES the navigator runs for /r2/mode, or None when another node drives.
    None (an old bridge) and "" (autonomous mode off) count as goto, as before."""
    if not mode or mode == "explore":     # Explore: Go to a point, with the goals the explore node gives
        return "goto"
    return mode if mode in NAV_MODES else None


def goal_wanted(mode, topic):
    """Is a goal on this topic for the planners in this mode? In Explore only the explore node's
    (/explore/goal): a click on the console's map does not mix in. In any other mode only /nav/goal."""
    return (topic == "/explore/goal") == (mode == "explore")


def leaves_explore(old, new):
    """Into or out of Explore: the planners run both it and Go to a point as goto, so they have to
    drop the goal themselves."""
    return (old == "explore") != (new == "explore")
