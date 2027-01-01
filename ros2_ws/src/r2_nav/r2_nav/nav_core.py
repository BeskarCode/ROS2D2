# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The navigator's logic, without ROS: go to a goal, steer round what the sensors see, stop at
the safety circle, and when blocked run a short sequence (wait, back up, turn); give up after
a few tries and stay stopped. The same code runs on the droid and in the simulator.

Frames: the pose is in odom (x, y, th); obstacle points are in base_link (x forward, y left);
headings are relative to the droid (0 = ahead, + = left). Sensors come from sensors.yaml.

nav.yaml (the web console's Navigation page edits it):

    safety_radius: 0.55       # m from the body centre: the droid keeps everything outside it
    slow_from: 0.80           # m beyond the circle where it starts slowing down
    max_speed: 0.35           # m/s (the Mega bridge caps at 0.4)
    max_turn_deg: 15          # deg/s (the bridge caps at 0.6 rad/s = 34)
    accel: 0.25               # m/s²: ramps applied by the node to what goes to the feet (40 kg)
    decel: 0.25               # m/s²: the same when slowing down (a hard stop cuts at once)
    brake_decel: 0.25         # m/s² R2 really stops with: sensors and lidar stop it earlier by
                              # v²/(2·brake_decel); measure it on the droid (docs: pruebas en el droide)
    turn_accel_deg: 20        # deg/s²: the same for turning
    max_drive_power: 40       # Sabertooth units, like ShadowMD's drivespeed: a cap on top of max_speed
    max_turn_power: 30        # Sabertooth units, like ShadowMD's turnspeed
    goal_tolerance: 0.25      # m
    filter: true              # median of 5 + smoothing on the distance sensors
    on_blocked: turn          # turn | reverse | wait
    allow_reverse: true
    give_up_after: 3          # tries; then it stops until it gets a new goal
    safety_cone_deg: 90       # something inside the circle within this angle of ahead stops it (90: the whole front half)
    search_turn: 0.5          # Go forward, boxed in: turns on the spot at this fraction of max_turn
    search_free: 0.3          # m beyond the circle that must be free ahead to leave that way
    search_wide_deg: 60       # a way out further off to a side than this is searched for slowly
    search_near: 0.1          # m beyond the circle: closer than this ahead counts as boxed in
    forward_stuck_s: 8        # s without moving 0.15 m in Go forward: search for a way out
    wait_max_s: 4             # blocked with on_blocked: wait: seconds it waits for the way to clear
    reverse_max: 0.30         # m it backs up (Go to a point with on_blocked: reverse; Go forward, Patrol and Free roam)
    recover_wait_s: 1.5       # Go forward / Patrol / Free roam blocked: s it waits before backing up
    heading_switch_cost: 0.15 # Go forward / Go to a point: how much it prefers the way out it already took
    sudden_wait_s: 1.0        # s it stays still for something that suddenly appears ahead, before backing up
    reaction_s: null          # s the distance sensors take to believe something new; null = 3 x HC-SR04 count x 40 ms
    stuck_after_s: 12         # s without getting 0.15 m closer to the goal counts as a try
    body: null                # R2's real shape instead of the circle (m from the outer feet's axle, the centre it turns
                              # about): {front, front_half_width, feet_front, feet_back, margin}. Straight on it then
                              # needs half_width + margin each side; on the spot, turn_room; null: the circle, always
    free_s: 0.8               # s with the front clear before heading for the goal again
    sounds: {auto_on: "S1:$11", obstacle: "S1:$21", blocked: "S1:$31", give_up: "S1:$41", arrived: "S1:$W"}
"""

import copy
import json
import math
import os
from dataclasses import dataclass, field

import numpy as np
import yaml

USER_CONFIG = os.path.expanduser("~/.config/ros2d2/nav.yaml")
EVENTS = ("auto_on", "obstacle", "blocked", "give_up", "arrived")
# Settings an older nav.yaml may still carry: accepted and dropped.
# sensors_may_stop_earlier: since 2026-12-19 a sensor's own stop distance always counts when larger.
OBSOLETE_KEYS = ("sensors_may_stop_earlier",)

DEFAULTS = {
    "safety_radius": 0.55, "slow_from": 0.80, "max_speed": 0.35, "max_turn_deg": 15, "accel": 0.25,
    "decel": 0.25, "brake_decel": 0.25, "turn_accel_deg": 20, "max_drive_power": 40, "max_turn_power": 30,
    "goal_tolerance": 0.25, "filter": True, "on_blocked": "turn",
    "allow_reverse": True, "give_up_after": 3,
    "safety_cone_deg": 90, "search_turn": 0.5, "search_free": 0.3, "search_wide_deg": 60, "search_near": 0.1,
    "forward_stuck_s": 8, "wait_max_s": 4.0, "reverse_max": 0.30, "stuck_after_s": 12.0, "free_s": 0.8,
    "recover_wait_s": 1.5, "reaction_s": None, "heading_switch_cost": 0.15, "sudden_wait_s": 1.0,
    "memory_s": 6.0, "half_width": 0.36, "reverse_speed": 0.15, "turn_room": 0.4, "body": None,
    "sounds": {"auto_on": "S1:$11", "obstacle": "S1:$21", "blocked": "S1:$31", "give_up": "S1:$41", "arrived": "S1:$W"},
    # Patrol and Free roam (the wander node and the navigator's top speed while wandering)
    "wander": {"max_speed": 0.15, "radius": 2.0, "turn_every_s": [8, 20], "turn_deg": [30, 120], "pause_chance": 0.3,
               "pause_s": [3, 8], "greet_size": 0.08, "greet_s": 10, "greet_cooldown_s": 20, "blocked_s": 3,
               "heading_home_deg": 30, "hello": "S1:$12", "idle_sounds": []},
    # map_nav (Go to a point on the map, Patrol along a route): null = the hardware profile's (profile.nav_settings)
    "map": {"tier": "auto", "plan_radius": 0.45, "lookahead": 0.8, "replan_s": None, "off_path_m": 0.5,
            "downsample": None, "fallback_s": 15.0},
    # Explore (the explore node and the navigator's top speed meanwhile)
    "explore": {"max_speed": 0.20, "radius": 8, "max_minutes": 15, "go_back": False},
}
# safety_radius stays above half the body (HALF_WIDTH): a smaller circle would let things touch a leg
RANGES = {"safety_radius": (0.40, 1.5), "slow_from": (0.3, 3.0), "max_speed": (0.05, 0.4), "max_turn_deg": (5, 34),
          "accel": (0.05, 2.0), "decel": (0.1, 2.0), "brake_decel": (0.05, 2.0), "turn_accel_deg": (5, 180), "max_drive_power": (5, 127), "max_turn_power": (5, 127),
          "goal_tolerance": (0.05, 1.0), "give_up_after": (1, 20),
          "safety_cone_deg": (20, 90), "search_turn": (0.2, 1.0), "search_free": (0.1, 1.0), "search_wide_deg": (20, 90),
          "search_near": (0.0, 0.5), "forward_stuck_s": (3, 30),
          "wait_max_s": (0.5, 30), "reverse_max": (0.05, 1.0), "stuck_after_s": (3, 60), "free_s": (0.2, 5.0),
          "recover_wait_s": (0.0, 10.0), "heading_switch_cost": (0.0, 1.0), "sudden_wait_s": (0.0, 5.0),
          "memory_s": (0.0, 30.0), "half_width": (0.25, 0.5), "reverse_speed": (0.05, 0.3), "turn_room": (0.2, 0.8)}
# the body block: how far its front reaches and half its width there, the outer feet ahead of and behind
# their axle, and what it keeps free each side (half_width is the outer feet's)
BODY_RANGES = {"front": (0.2, 0.8), "front_half_width": (0.05, 0.4), "feet_front": (0.05, 0.5),
               "feet_back": (0.05, 0.5), "margin": (0.03, 0.3)}
BLOCKED_MODES = ("turn", "reverse", "wait")
WANDER_RANGES = {"max_speed": (0.05, 0.4), "radius": (0.5, 10), "pause_chance": (0, 1), "greet_size": (0.02, 0.5),
                 "greet_s": (2, 60), "greet_cooldown_s": (0, 300), "blocked_s": (1, 20), "heading_home_deg": (0, 90)}
WANDER_PAIRS = {"turn_every_s": (2, 120), "turn_deg": (10, 180), "pause_s": (0.5, 30)}   # [min, max] within these
EXPLORE_RANGES = {"max_speed": (0.05, 0.4), "radius": (2, 30), "max_minutes": (1, 60)}
MAP_TIERS = ("auto", "light")   # light forces the A* planner on hardware that could run Nav2
MAP_RANGES = {"plan_radius": (0.3, 1.0), "lookahead": (0.3, 3.0), "off_path_m": (0.2, 3.0), "fallback_s": (1, 120),
              "replan_s": (0.5, 30), "downsample": (1, 4)}
MAP_NULLABLE = ("replan_s", "downsample")   # null: the hardware profile's value
from r2_nav.sound import SOUND  # noqa: E402  (here too: the navigator and older code import it from nav_core)

from r2_nav.bridge_units import BridgeUnits  # noqa: E402
from r2_nav.obstacle_memory import ObstacleMemory  # noqa: E402
from r2_nav.profile import PI4_SETTINGS  # noqa: E402
from r2_nav.recovery import RecoveryLadder  # noqa: E402
TURN_ROOM = 0.4          # m: something closer than this to the centre and it does not even turn on the spot
SONAR_SLOT_S = 0.040     # s each HC-SR04 gets in turn (the Pico fires them one at a time, SonarRing.h)
REACTION_MAX = 1.5       # s: the largest reaction_s nav.yaml accepts
PUSH_SAME_SIDE_S = 30.0  # s: a push this soon after the last one searches the same side again
LADDER_AGAIN_S = 5.0     # s after a recovery ladder ended: blocked again this soon goes straight to the search
WANDER_GIVE_UP_AFTER = 3  # Patrol / Free roam: this many give-ups in a row and it stops until the mode changes
WANDER_FREED_M = 0.5     # m travelled since the last give-up that starts the count again
WANDER_STOPPED = "boxed in: gave up 3 times in a row: stopped until the mode is switched again"
OBSTACLE_QUIET = 3.0     # s between two "obstacle" sounds
HALF_WIDTH = 0.36        # m: half the droid's width (feet), for the corridor it needs
PROGRESS_RESETS = 0.5    # m closer to the goal since the last failed try: the count starts again
DRIFT_AWAY = 0.5         # m further from the goal than the closest it got: counts as a try
EXPLORE_MEMORY_S = 6.0   # s at most in Explore: in 30 s the sonars' echoes off a door's sides add up and close it (9 of 12
                         # crossings of a 1.4 m door, 12 of 12 with 6 s); what is low and near stays on its map instead
LOW_READ_M = 0.6         # m: a sonar or ToF reading up to this goes on Explore's map: further off its cone is too wide to say where
LOW_SEND_S = 30.0        # s it is given for
LOW_TIMES = 3            # readings in the same place before it does: a ghost echo is one
PATH_STALE = 1.0         # s: a goal from the map plan (/nav/path_goal) older than this is no plan: hard stop
LOCALIZED_STALE = 1.0    # s: an older /map_nav/localized (map_nav died, its last word latched) counts as lost
PLAN_CANCELLED = "cancelled: waiting for a new goal"   # why, while a cancel keeps the plan's goals out
PLAN_REPLACED = "replaced by an odom goal: waiting for a new goal"   # why, while an odom goal keeps them out
REQUEST_STALE = 0.3      # s: a Nav2 velocity request older than this is none (the bridge's watchdog): hard stop
MAP_NAV_STALE = 1.0      # s: an older /map_nav/state (map_nav died) lets no Nav2 request through
NAV2_MODES = ("goto", "patrol")   # the modes Nav2 may drive in (through the navigator)
REPEAT_ARRIVAL_S = 0.5   # s after reaching a map goal: a plan goal on the same spot is the old one, in flight
# the Mega bridge's units (m/s and rad/s to foot units): bridge_units.BridgeUnits, kept calibrated by the nodes
SIDE_SLOW_MIN = 0.3        # things beside the path slow R2 down to this fraction at most
SIDE_CLEAR = 0.12          # m: with the body block, what passes at least this far from it slows R2 less...
SIDE_CLEAR_MIN = 0.8       # ...down to this fraction (2026-12-28: at 0.35 m from its side it crept at 0.075 m/s)
SIDE_TIGHT = 0.05          # m: passing this near its side it goes at SIDE_SLOW_MIN; in between, in proportion
PIVOT_AHEAD = 0.5          # m beyond the circle: the way it would take closes there, it turns on the spot in time
PIVOT_SEE = 0.9            # m beyond the circle: the same when the way it wants is PIVOT_TURN or more to a side
PIVOT_TURN = math.radians(35)
PIVOT_GAIN = 0.5           # m more than now the way out must have: else it goes on as it was
WANDER_DETOUR_S = 5.0    # s Patrol / Free roam keep the way out of a search before the head's course counts again
REAR_ROOM = 0.15         # m behind the body that must be free (and seen) to back up
NO_VIEW_AHEAD = "no sensor looks ahead (lidar or front sensor reporting): not moving where it cannot see"
NO_VIEW_BEHIND = "no sensor looks behind: not backing up where it cannot see"


def nav2_request_allowed(now, mode, auto_on, mn_state, mn_t):
    """May Nav2's velocity requests drive now: autonomous on, Go to a point or Patrol, and map_nav's
    /map_nav/state (mn_state, received at mn_t) current, on the nav2 tier and following a plan.
    An old state (a map_nav that died) lets nothing through."""
    return bool(auto_on and mode in NAV2_MODES and isinstance(mn_state, dict) and mn_t is not None
                and now - mn_t <= MAP_NAV_STALE
                and mn_state.get("tier") == "nav2" and mn_state.get("state") == "following")


def patrol_map_held(now, tier, mode, mn_state, mn_t):
    """map_nav holds Patrol's route (a cancel, a give-up: /map_nav/state "held"): on the nav2 tier, in
    Patrol, from a current state only. Then the wander takes no course and R2 stays still."""
    return bool(tier == "nav2" and mode == "patrol" and isinstance(mn_state, dict) and mn_t is not None
                and now - mn_t <= MAP_NAV_STALE and mn_state.get("held") is True)


NAV2_RELEASED = ("idle", "route done", "fallback", "off", "no path")   # map_nav states that end a lost hold


def nav2_hold_lost(now, mn_state, mn_t, localized):
    """Nav2 was driving and map_nav no longer lets it: hold a hard stop ("localization lost", as the light
    tier does for a map goal) while R2 is lost on the map or map_nav is silent, instead of handing the
    feet to Patrol's wander. Released when map_nav says the goal ended or falls back on purpose."""
    if not isinstance(mn_state, dict) or mn_t is None or now - mn_t > MAP_NAV_STALE:
        return True
    if mn_state.get("state") in NAV2_RELEASED:
        return False                     # ended, or fallen back on purpose (still lost: the light tier wanders too)
    return not localized or mn_state.get("state") != "following"


def twist_of(msg):
    """(v, w) of a Twist (Jazzy's Nav2) or a TwistStamped (Lyrical's): linear.x, angular.z."""
    t = getattr(msg, "twist", msg)
    return float(t.linear.x), float(t.angular.z)


class NavConfigError(ValueError):
    pass


NAV_CONFIG_ENV = "R2_NAV_CONFIG"   # a nav.yaml that wins over both (the map bench's own, never the user's file)


def config_path(default):
    forced = os.environ.get(NAV_CONFIG_ENV)
    if forced:
        return forced
    return USER_CONFIG if os.path.isfile(USER_CONFIG) else default


def parse_nav(text):
    """nav.yaml -> settings with the defaults filled in. Raises NavConfigError naming the key."""
    try:
        raw = yaml.safe_load(text) or {}
    except yaml.YAMLError as e:
        raise NavConfigError(f"YAML: {e}") from None
    if not isinstance(raw, dict):
        raise NavConfigError("nav.yaml must be a list of key: value")
    cfg = copy.deepcopy(DEFAULTS)
    for k, v in raw.items():
        if k in OBSOLETE_KEYS:
            continue
        if k not in DEFAULTS:
            raise NavConfigError(f"{k}: unknown setting")
        if k == "sounds":
            if not isinstance(v, dict):
                raise NavConfigError("sounds: must be a block of event: command")
            for ev, cmd in v.items():
                if ev not in EVENTS:
                    raise NavConfigError(f"sounds.{ev}: unknown event")
                if cmd in (None, ""):
                    cmd = ""
                elif not isinstance(cmd, str) or not SOUND.match(cmd):
                    raise NavConfigError(f"sounds.{ev}: must be empty or a command like S1:$11")
                cfg["sounds"][ev] = cmd
            continue
        if k == "wander":
            cfg["wander"] = _parse_wander(v)
            continue
        if k == "map":
            cfg["map"] = _parse_map(v)
            continue
        if k == "explore":
            cfg["explore"] = _parse_explore(v)
            continue
        if k == "body":
            cfg["body"] = _parse_body(v)
            continue
        cfg[k] = v
    for k, (lo, hi) in RANGES.items():
        v = cfg[k]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not lo <= v <= hi:
            raise NavConfigError(f"{k}: must be a number from {lo} to {hi}")
    for k in ("filter", "allow_reverse"):
        if not isinstance(cfg[k], bool):
            raise NavConfigError(f"{k}: must be true or false")
    if cfg["on_blocked"] not in BLOCKED_MODES:
        raise NavConfigError(f"on_blocked: must be one of {', '.join(BLOCKED_MODES)}")
    r = cfg["reaction_s"]
    if r is not None and (isinstance(r, bool) or not isinstance(r, (int, float)) or not math.isfinite(r)
                          or not 0.0 <= r <= REACTION_MAX):
        raise NavConfigError(f"reaction_s: must be null (automatic) or a number from 0 to {REACTION_MAX}")
    err = body_error(cfg)
    if err:
        raise NavConfigError(err)
    cfg["give_up_after"] = int(cfg["give_up_after"])
    return cfg


def body_error(cfg):
    """Why the settings would let things touch the body (None: fine). The node checks it on every live
    change too: each setting alone is in its range, but the circle and the room to turn are measured
    from the centre and must reach past half the body."""
    if cfg["safety_radius"] <= cfg["half_width"]:
        return "safety_radius: must be wider than half_width (half the body), or things touch a leg"
    if cfg["turn_room"] < cfg["half_width"]:
        return "turn_room: must be at least half_width (half the body), or the feet hit things when turning"
    b = cfg.get("body")
    if b and cfg["safety_radius"] <= b["front"]:
        return "safety_radius: must reach past body.front, or things touch the front before it stops"
    if b and cfg["turn_room"] < body_sweep(cfg):
        return f"turn_room: must be at least what the body sweeps when it turns ({body_sweep(cfg):.2f})"
    return None


def body_sweep(cfg):
    """m from the centre to the farthest point of the body block: what a turn on the spot sweeps."""
    b = cfg["body"]
    return max(b["front"], math.hypot(max(b["feet_front"], b["feet_back"]), cfg["half_width"]))


def _number(v):
    return not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(v)


def wander_param_error(key, value):
    """Why one wander setting is wrong ("wander.<key>: ..."), or None when it is fine."""
    name = f"wander.{key}"
    if key in WANDER_RANGES:
        lo, hi = WANDER_RANGES[key]
        return None if _number(value) and lo <= value <= hi else f"{name}: must be a number from {lo} to {hi}"
    if key in WANDER_PAIRS:
        lo, hi = WANDER_PAIRS[key]
        ok = (isinstance(value, (list, tuple)) and len(value) == 2 and all(_number(v) and lo <= v <= hi for v in value)
              and value[0] <= value[1])
        return None if ok else f"{name}: must be [min, max] with min <= max, from {lo} to {hi}"
    if key == "hello":
        return None if value in (None, "") or (isinstance(value, str) and SOUND.match(value)) else             f"{name}: must be empty or a command like S1:$12"
    if key == "idle_sounds":
        ok = isinstance(value, (list, tuple)) and all(isinstance(v, str) and SOUND.match(v) for v in value)
        return None if ok else f"{name}: must be a list of commands like S1:$15"
    return f"{name}: unknown setting"


def declare_wander(node, w):
    """Declare every wander setting as a ROS parameter "wander.<key>" (the navigator and the wander node).
    Pairs are double arrays, idle_sounds a string array (typed: an empty list says nothing about its type)."""
    from rcl_interfaces.msg import ParameterDescriptor, ParameterType
    for k, v in w.items():
        if k == "idle_sounds":
            node.declare_parameter(f"wander.{k}", list(v), ParameterDescriptor(type=ParameterType.PARAMETER_STRING_ARRAY))
        elif isinstance(v, list):
            node.declare_parameter(f"wander.{k}", [float(x) for x in v])
        elif k == "hello":
            node.declare_parameter(f"wander.{k}", v)
        else:
            node.declare_parameter(f"wander.{k}", float(v))


def _parse_wander(v):
    if not isinstance(v, dict):
        raise NavConfigError("wander: must be a block of key: value")
    w = copy.deepcopy(DEFAULTS["wander"])
    for k, val in v.items():
        err = wander_param_error(k, val)
        if err:
            raise NavConfigError(err)
        w[k] = list(val) if isinstance(val, tuple) else ("" if val is None else val)
    return w


def explore_param_error(key, value):
    """Why one explore setting is wrong ("explore.<key>: ..."), or None when it is fine."""
    name = f"explore.{key}"
    if key in EXPLORE_RANGES:
        lo, hi = EXPLORE_RANGES[key]
        return None if _number(value) and lo <= value <= hi else f"{name}: must be a number from {lo} to {hi}"
    if key == "go_back":
        return None if isinstance(value, bool) else f"{name}: must be true or false"
    return f"{name}: unknown setting"


def declare_explore(node, e):
    """Declare the explore settings as ROS parameters "explore.<key>" (the navigator and the explore node)."""
    for k, v in e.items():
        node.declare_parameter(f"explore.{k}", v if isinstance(v, bool) else float(v))


def _parse_explore(v):
    if not isinstance(v, dict):
        raise NavConfigError("explore: must be a block of key: value")
    for k, val in v.items():
        err = explore_param_error(k, val)
        if err:
            raise NavConfigError(err)
    return {**DEFAULTS["explore"], **v}


def _parse_body(v):
    """The body block (from the file only; it is no ROS parameter): null, or every key."""
    if v is None:
        return None
    if not isinstance(v, dict):
        raise NavConfigError("body: must be null or a block of key: value")
    for k in v:
        if k not in BODY_RANGES:
            raise NavConfigError(f"body.{k}: unknown setting")
    for k, (lo, hi) in BODY_RANGES.items():
        if not _number(v.get(k)) or not lo <= v[k] <= hi:
            raise NavConfigError(f"body.{k}: must be a number from {lo} to {hi}")
    return {k: float(v[k]) for k in BODY_RANGES}


def _parse_map(v):
    """The map block (map_nav reads it from the file; it is no ROS parameter): every key optional."""
    if not isinstance(v, dict):
        raise NavConfigError("map: must be a block of key: value")
    m = copy.deepcopy(DEFAULTS["map"])
    for k, val in v.items():
        if k not in m:
            raise NavConfigError(f"map.{k}: unknown setting")
        if k == "tier":
            if val not in MAP_TIERS:
                raise NavConfigError(f"map.tier: must be one of {', '.join(MAP_TIERS)}")
        elif val is None and k in MAP_NULLABLE:
            pass
        else:
            lo, hi = MAP_RANGES[k]
            if not _number(val) or not lo <= val <= hi or (k == "downsample" and val != int(val)):
                kind = "a whole number" if k == "downsample" else "a number"
                null = "null (the hardware's) or " if k in MAP_NULLABLE else ""
                raise NavConfigError(f"map.{k}: must be {null}{kind} from {lo} to {hi}")
            if k == "downsample":
                val = int(val)
        m[k] = val
    return m


def course_fresh(course, now, stale):
    """Is (time, rad) recent enough to drive along? None (none yet) is not."""
    return course is not None and now - course[0] < stale


def load_nav(path):
    with open(path, encoding="utf-8") as f:
        return parse_nav(f.read())


def clamp_param(name, value):
    """A setting changed live, kept inside its range (the page and ros2 param set use this)."""
    if name in RANGES:
        lo, hi = RANGES[name]
        v = min(max(float(value), lo), hi)
        return int(round(v)) if name == "give_up_after" else v
    return value


def foot_jams(text):
    """(moving, turning) jams of a /foot/loop line, or None: a warning or an old bridge says nothing of them."""
    try:
        d = json.loads(text)
    except ValueError:
        return None
    if not isinstance(d, dict) or d.get("want") is None:
        return None
    return tuple(n if isinstance(n, int) and not isinstance(n, bool) else 0 for n in (d.get("jams"), d.get("turn_jams")))


def foot_turn(text):
    """The way the feet push to turn in a /foot/loop line: 1 left, -1 right, 0 none or not said."""
    try:
        u = json.loads(text).get("turn")
    except (ValueError, AttributeError):
        return 0
    return (u > 0) - (u < 0) if isinstance(u, (int, float)) else 0


def ramp(current, wanted, max_step):
    """One step towards `wanted`, no bigger than max_step: no jumps for the feet."""
    return current + max(-max_step, min(max_step, wanted - current))


def state_json(d, goal, heading_odom, filtered, raw, ignored=(), mode="goto", sources=None, stamp=None,
               odom_quality=None, goal_source="odom"):
    """What /nav/state carries for the web page (one JSON object). sources: {name: s since its
    last message} for odom, the lidar and each distance sensor (None: never heard). stamp: when it
    was published (Pi wall clock, s), so the page can tell a message held up on the way from a
    current one: the telemetry is only valid while it is current. goal_source: Navigator.goal_source."""
    r = lambda v: None if v is None else round(v, 3)   # noqa: E731
    return json.dumps({
        "state": d.state, "why": d.why, "v": round(d.v, 3), "w": round(d.w, 3),
        "heading": r(heading_odom), "tries": d.tries, "goal": list(goal) if goal else None,
        "stops": {k: r(v) for k, v in d.stops.items()},
        "filtered": {k: r(v) for k, v in filtered.items()}, "raw": {k: r(v) for k, v in raw.items()},
        "ignored": list(ignored), "mode": mode,
        "lost": list(d.lost), "sources": {k: (None if v is None else round(v, 2)) for k, v in (sources or {}).items()},
        "stamp": r(stamp), "odom_quality": odom_quality,
        "open": [[round(h, 3), round(c, 2)] for h, c in d.open],
        "goal_source": goal_source, **stop_json(d),
    })


def stop_json(d):
    """stopped_by and floor of a decision, rounded: the same keys in /nav/state, /follow/state and
    /come/state."""
    r = lambda v: None if v is None else round(float(v), 3)   # noqa: E731
    by = d.stopped_by
    if by is not None:
        lim = by["limits"]
        by = {**by, "reading": r(by["reading"]), "limits": [r(v) for v in lim] if isinstance(lim, list) else r(lim)}
    return {"stopped_by": by, "floor": {n: [r(v) for v in lim] for n, lim in d.floor.items()}}


def floor_bands(sensors):
    return {n: list(floor_limits(s)) for n, s in sensors.items() if is_floor(s)}


def parse_path_goal(text):
    """/nav/path_goal's JSON {"x", "y", "remaining", "final"} (odom, m) -> a dict of finite floats and
    a bool, or None when it is not that (bad JSON, a missing key, NaN, a negative remaining...)."""
    try:
        g = json.loads(text)
    except ValueError:
        return None
    if not isinstance(g, dict) or not isinstance(g.get("final"), bool):
        return None
    out = {}
    for k in ("x", "y", "remaining"):
        v = g.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            return None
        out[k] = float(v)
    if out["remaining"] < 0:
        return None
    out["final"] = g["final"]
    return out


CURVE_AHEAD = 1.3          # m beyond the circle: the way it goes closes there, it starts a curve to a freer one
CURVE_GAIN = 0.4           # m more than now that way must have
CURVE_MIN, CURVE_MAX = math.radians(15), math.radians(120)   # less: steering does it; more: on the spot
CURVE_DONE = math.radians(12)     # this near the way it wanted: straight on along it
CURVE_KEEP = 0.12          # m kept between R2's shape and things along the curve
CURVE_SPEEDS = (1.0, 0.8, 0.6)    # of the most speed, tried in this order: slower is tighter
CURVE_LEAST = 0.12         # m/s: asked less, the feet roll at this (the bridge's SpeedLoop)
TIGHT_SPEEDS = (0.15, 0.12)          # m/s: one foot pushes and the other hardly moves (0.15 m/s at 30 deg/s)
TIGHT_TURNS = tuple(math.radians(a) for a in (20, 40, 60, 80, 100, 120))
TIGHT_RAMP = 2.0           # times turn_accel_deg: it goes into a tight curve sooner (shape's quick)...
TIGHT_SURE = 1.5           # ...but only this much counts when it looks whether the curve is free
ROLL_TURNS = tuple(math.radians(a) for a in (40, 70, 100))   # how far round it looks for a way out rolling
ROLL_FIRST = 0.04          # m straight on from standing before it turns: once rolling the feet turn it easily
ROLL_ROOM = 0.10           # m beyond the circle free ahead to start rolling
ROLL_AGAIN = 0.5           # m from where it last began to roll out: nearer, it turns on the spot as before
RETRACE_M = 0.10           # m at most it goes back over its own steps to free a turn that jammed
BACK_S = 6.0               # s at most for it: the feet rest ~1 s after the jam and then push little by little; with
                           # 3.5 s it ended as they were about to move him, 2 cm instead of 10 (2027-01-01)
RETRACE_S = 20.0           # s: steps older than this do not count as free any more (somebody may be there)
RETRACE_OFF = 0.03         # m off its own line, and
RETRACE_TURN = math.radians(8)     # turned from it, at most
PIVOT_FINISH = 0.6                         # of the way to the freer way, at least, before going on
PIVOT_FINISH_MAX = math.radians(45)
SEARCH_MIN_AFTER_PUSH = math.radians(45)   # after a push the lidar caught: turn at least this before going on


class ScanProgress:
    """Is R2 really getting anywhere? For an /odom made only from the commands (no rf2o), which says
    it moves while R2 pushes something it cannot see. True when, over window_s, the feet were told
    to go at least min_travel but what the lidar sees straight ahead got less than min_change closer,
    with something within `far` all the time (in open space there is nothing to measure against)."""

    def __init__(self, window_s=3.0, min_travel=0.15, min_change=0.03, far=2.9):
        self.window_s, self.min_travel, self.min_change, self.far = window_s, min_travel, min_change, far
        self.reset()

    def reset(self):
        self.samples = []      # (t, v, ahead_m)
        self.start = None

    def update(self, now, v, ahead_m):
        if self.start is None:
            self.start = now
        self.samples.append((now, v, ahead_m))
        self.samples = [x for x in self.samples if x[0] >= now - self.window_s]
        if now - self.start < self.window_s or len(self.samples) < 2:
            return False
        travel = sum(a[1] * (b[0] - a[0]) for a, b in zip(self.samples, self.samples[1:]))
        aheads = [x[2] for x in self.samples]
        return travel >= self.min_travel and max(aheads) - ahead_m < self.min_change and max(aheads) < self.far


# ---------- geometry ----------

def wrap(a):
    return math.atan2(math.sin(a), math.cos(a))


# the floor rule (mode, calibration, 3 cm margins) is r2_sensors.floor's, shared with the simulator and
# the console; floor_distance is what a floor sensor reads on a flat floor (calibrated, else computed)
from r2_sensors.floor import floor_limits, floor_problem, is_floor  # noqa: E402,F401
from r2_sensors.floor import floor_normal as floor_distance  # noqa: E402,F401


def is_lidar(s):
    return s["type"] == "rplidar_c1"


def lidar_blind(s):
    """The lidar's blind sectors as R2 sees them (from, counter-clockwise, to; degrees round its yaw).
    They are written in the lidar's own degrees; upside down its scan is mirrored, so are they (as
    r2_sensors' scan_sectors). Missed, the droid's hanging lidar was 'blind ahead' (2026-12-19)."""
    secs = s.get("blind_sectors", []) or []
    return [(-b, -a) for a, b in secs] if s.get("inverted") else [(a, b) for a, b in secs]


TYPE_FOV = {"rplidar_c1": 200.0, "vl53l0x": 25.0, "hcsr04": 30.0}   # deg, as r2_sensors.config


def sees(sensors, bearing, scan_on, ranges):
    """True when a sensor that is reporting (the lidar while it scans, a distance sensor in
    `ranges`) looks along this bearing (base_link, rad, 0 = ahead, + = left). Floor sensors and the
    lidar's blind sectors do not count. R2 only drives where something can see."""
    for n, s in sensors.items():
        if is_floor(s) or (is_lidar(s) and not scan_on) or (not is_lidar(s) and n not in ranges):
            continue
        rel = math.degrees(wrap(bearing - math.radians(s.get("yaw_deg", 0.0))))
        if abs(rel) > (s.get("fov_deg") or TYPE_FOV.get(s["type"], 25.0)) / 2 + 1e-6:
            continue
        if is_lidar(s) and any((rel - a) % 360 <= (b - a) % 360 for a, b in lidar_blind(s)):
            continue
        return True
    return False


def to_circle(s, radius):
    """Distance from the sensor to the safety circle along its beam (0 if it is outside)."""
    ux, uy = math.cos(math.radians(s["yaw_deg"])), math.sin(math.radians(s["yaw_deg"]))
    pu = s["x"] * ux + s["y"] * uy
    pp = s["x"] ** 2 + s["y"] ** 2
    return max(0.0, -pu + math.sqrt(max(0.0, pu * pu - (pp - radius * radius))))


def brake_speed(asked, seen):
    """The speed to brake from (m/s): the faster of the one asked and the one the odometry measures.
    2026-12-19: asked 0.07 it went 0.16-0.18 (the bridge's least is 0.12), so the stop counted 1 cm
    of braking where it needed 6 and R2 ended 13 cm from a box. No (or a broken) measure: asked."""
    if seen is None or not math.isfinite(seen):
        return abs(asked)
    return max(abs(asked), abs(seen))


def braking(speed, cfg):
    """Metres it takes to stop from `speed` with the deceleration R2 really stops with."""
    return speed * speed / (2 * cfg["brake_decel"])


def as_points(points):
    """Obstacle points as an N x 2 array (they may come as a list of (x, y) or as an array)."""
    return np.asarray(points, dtype=np.float64).reshape(-1, 2)


def nearest_ahead(points):
    """Distance from the body centre to the nearest thing in the front half (3.0 if none)."""
    p = as_points(points)
    p = p[p[:, 0] > 0]
    return float(np.hypot(p[:, 0], p[:, 1]).min()) if len(p) else 3.0


def side_slow(points, heading, cfg):
    """The fraction of the speed that what lies beside the way leaves (SIDE_SLOW_MIN..1): the nearer, the
    slower. With the body block, by the gap it leaves at R2's side as it passes, straight on or along the
    heading it turns to: SIDE_TIGHT or less SIDE_SLOW_MIN, SIDE_CLEAR beyond its way SIDE_CLEAR_MIN. What is
    in the way is not slowed for here: clearance() and in_the_way() do that."""
    slow = lambda d: max(0.0, min(1.0, (d - cfg["safety_radius"]) / cfg["slow_from"]))   # noqa: E731
    p = as_points(points)
    least = max(SIDE_SLOW_MIN, slow(nearest_ahead(p)))
    if not cfg.get("body") or not len(p):
        return least
    off = np.minimum(np.abs(p[:, 1]), np.abs(p[:, 1] * math.cos(heading) - p[:, 0] * math.sin(heading)))
    ahead = p[:, 0] > 0
    gap = (off[ahead] - cfg["half_width"] - SIDE_TIGHT) / (way_half(cfg) - cfg["half_width"] + SIDE_CLEAR - SIDE_TIGHT)
    near = np.clip((np.hypot(p[ahead, 0], p[ahead, 1]) - cfg["safety_radius"]) / cfg["slow_from"], 0.0, 1.0)
    k = np.maximum(near, SIDE_SLOW_MIN + (SIDE_CLEAR_MIN - SIDE_SLOW_MIN) * np.clip(gap, 0.0, 1.0))
    return max(least, float(k.min())) if len(k) else 1.0


def stop_distances(sensors, cfg):
    """{name: metres}: where each sensor stops the droid. 0 = never (lidar). A floor sensor stops
    it when it reads less than this (something low) or more than its high limit (no floor):
    floor_limits().

    A distance sensor stops it at the larger of where the safety circle falls along its beam and
    its own stop_distance: a sensor may stop R2 earlier than the circle, never later. A smaller
    own distance has no effect (2026-12-19: no switch any more, obstacles rule)."""
    out = {}
    for name, s in sensors.items():
        if is_lidar(s):
            out[name] = 0.0
            continue
        if is_floor(s):
            out[name] = floor_limits(s)[0]
            continue
        edge = to_circle(s, cfg["safety_radius"])
        if cfg.get("body") and abs(s["yaw_deg"]) < 90 and s["yaw_deg"]:
            # with its real shape, one that looks to a side stops it for what is in its way, not beside it
            side = math.copysign(1, s["yaw_deg"])
            edge = min(edge, max(0.0, way_half(cfg) - INSIDE_MARGIN - side * s["y"]) / abs(math.sin(math.radians(s["yaw_deg"]))))
        out[name] = max(edge, s.get("stop_distance", 0.0))
    return out


class RangeFilter:
    """Fed with every reading as it arrives (not at the node's tick). Median of the last n
    readings (one ghost echo or one lost echo changes nothing), then exponential smoothing. None
    (nothing seen) when fewer than 3 of the last n saw something: something is believed after 3
    readings and let go after 3 empty ones, so one clean reading never clears a stop."""

    def __init__(self, n=5, alpha=0.5, alpha_closer=1.0):
        # coming closer is not smoothed (alpha_closer 1: the median at once); going away still is
        self.n, self.alpha, self.alpha_closer, self.hist, self.value = n, alpha, alpha_closer, [], None

    def reset(self):
        """After a silence: no old readings mixed with the new ones."""
        self.hist, self.value = [], None

    def update(self, reading):
        self.hist = (self.hist + [reading])[-self.n:]
        vals = sorted(v for v in self.hist if v is not None)
        if len(vals) < 3:
            self.value = None
            return None
        med = vals[len(vals) // 2]
        a = self.alpha_closer if self.value is not None and med < self.value else self.alpha
        self.value = med if self.value is None else self.value + a * (med - self.value)
        return self.value


def points_from(scan_xy, ranges, sensors):
    """Obstacle points in base_link (an N x 2 array): the lidar's, plus one per distance sensor
    that sees something."""
    pts = []
    for name, d in ranges.items():
        s = sensors.get(name)
        if s is None or d is None or is_lidar(s):
            continue
        if is_floor(s):
            if floor_problem(s, d) == "something low":      # where the beam hit it, on the ground
                h = d * math.cos(math.radians(s["pitch_deg"]))
                a = math.radians(s["yaw_deg"])
                pts.append((s["x"] + h * math.cos(a), s["y"] + h * math.sin(a)))
            continue
        # it could be anywhere in its cone: the centre and both edges (what it sees at the edge is
        # not put on the axis, outside the corridor)
        a = math.radians(s["yaw_deg"])
        half = math.radians(s.get("fov_deg", 0.0)) / 2
        for k in ((0.0, -half, half) if half > 0 else (0.0,)):
            pts.append((s["x"] + d * math.cos(a + k), s["y"] + d * math.sin(a + k)))
    lidar = as_points(scan_xy if scan_xy is not None else ())
    return np.vstack((lidar, as_points(pts))) if pts else lidar


DROP_MEMORY_S = 30.0      # s a step down is remembered: longer than a whole search turn, and steps do not walk away
DROP_HOLD_M = 1.0         # m: Follow and Come here do not forget a step down this near, however long they wait there
DROP_ACROSS = (-0.2, -0.1, 0.0, 0.1, 0.2)   # m: an edge is a line, not the one point the beam found


def floor_point(s):
    """Where a floor sensor's beam meets a flat floor (base_link x, y)."""
    h = s["z"] / math.tan(math.radians(s["pitch_deg"]))
    a = math.radians(s["yaw_deg"])
    return (s["x"] + h * math.cos(a), s["y"] + h * math.sin(a))


class DropMemory(ObstacleMemory):
    """Where a floor sensor found no floor (a step down), for DROP_MEMORY_S: turning away, nothing sees the
    edge any more, and R2 came back to it from the side, closer each time. The navigator, Follow and Come
    here each keep one.
    hold_m: one this near R2 does not get old. Follow waits at the edge for as long as the person stands
    beyond it, and after the 30 s it went on towards them (2026-12-24)."""

    def __init__(self, size_m=4.0, cell_m=0.10, hold_m=0.0):
        super().__init__(size_m, cell_m, DROP_MEMORY_S)
        self.hold_m = hold_m

    def see(self, now, pose, sensors, ranges, floor_seen):
        """Keeps what these readings say, then all it remembers (N x 2, base_link). No pose: nothing."""
        if pose is None:
            return np.zeros((0, 2))
        for n, s in sensors.items():
            if is_floor(s) and n in floor_seen and n in ranges and floor_problem(s, ranges[n]) == "no floor":
                (x, y), a = floor_point(s), math.radians(s["yaw_deg"])
                self.add(now, pose, [(x - k * math.sin(a), y + k * math.cos(a)) for k in DROP_ACROSS])
        self._expire(now)
        if self.hold_m and self.any:
            self.t[(self.src != 0) & (np.hypot(self.hx - pose[0], self.hy - pose[1]) <= self.hold_m)] = now
        return self.points(now, pose)


LIDAR_MEMORY_M = 1.3       # m from the centre: farther than this R2 does not need what the lidar saw


class LidarMemory(ObstacleMemory):
    """What the lidar saw near R2, once it is beside or behind it where the lidar does not look, for
    DROP_MEMORY_S. With the body block R2 passes close to things (a door's side, a leg): forgotten, it
    turned into them. Only what is out of the lidar's sight comes from here: where it looks, what it
    sees now is what there is."""

    def __init__(self, size_m=4.0, cell_m=0.05):
        super().__init__(size_m, cell_m, DROP_MEMORY_S)

    def see(self, now, pose, lidar, scan_xy):
        """Keeps this scan's near points, then the remembered ones out of its sight (N x 2, base_link)."""
        if pose is None or lidar is None:
            return np.zeros((0, 2))
        if scan_xy is not None:
            self._forget_in_view(pose, lidar)
            p = as_points(scan_xy)
            self.add(now, pose, p[np.hypot(p[:, 0], p[:, 1]) <= LIDAR_MEMORY_M])
        pts = self.points(now, pose)
        return pts[~lidar_view(lidar, pts[:, 0], pts[:, 1])] if len(pts) and scan_xy is not None else pts

    def _forget_in_view(self, pose, lidar):
        if not self.any:
            return
        i, j = np.nonzero(self.src)
        dx, dy = self.hx[i, j] - pose[0], self.hy[i, j] - pose[1]
        c, s = math.cos(pose[2]), math.sin(pose[2])
        gone = lidar_view(lidar, c * dx + s * dy, -s * dx + c * dy)
        i, j = i[gone], j[gone]
        self.t[i, j], self.src[i, j], self.hx[i, j], self.hy[i, j] = -np.inf, 0, np.nan, np.nan


def lidar_view(s, x, y):
    """Which of these points (arrays, base_link) are in the directions the lidar looks along."""
    rel = np.degrees(np.arctan2(y - s["y"], x - s["x"])) - s.get("yaw_deg", 0.0)
    rel = (rel + 180.0) % 360.0 - 180.0
    ok = np.abs(rel) <= (s.get("fov_deg") or TYPE_FOV["rplidar_c1"]) / 2
    for a, b in lidar_blind(s):
        ok &= (rel - a) % 360 > (b - a) % 360
    return ok


OPEN_RELS = [math.radians(a) for a in range(-90, 91, 30)]   # the ways Decision.open measures (item 9)
UNKNOWN_CLEAR = 0.5       # m: what a way nothing looks along counts as (Decision.open, wander_core.open_at)
LIDAR_EXPLAINS = 0.15     # m: a distance sensor's reading this close to a lidar point is the lidar's too
# m: a lidar point farther than the reading by more than this does not explain it (a sofa behind a low
# box). A ToF is precise (about 1.5 cm); a sonar's noise (2-4 cm), ghosts and the filter's lag need the
# full LIDAR_EXPLAINS, or every wall it reads would be remembered as its whole cone
LIDAR_BEHIND = {"vl53l0x": 0.05}


def lidar_explains(scan_xy, s, d):
    """True when the lidar sees something where this sonar / ToF reading (d m) puts it: in its cone,
    at about that distance and, for a ToF, not behind it. Then the reading is not only the distance
    sensors' (a wall, a person walking past) and the obstacle memory does not keep it. For a ToF a
    lidar point behind the reading (a sofa behind a low box the lidar passes over) does not explain it."""
    lidar = as_points(scan_xy if scan_xy is not None else ())
    if not len(lidar):
        return False
    if is_floor(s):
        d = d * math.cos(math.radians(s["pitch_deg"]))
    rx, ry = lidar[:, 0] - s["x"], lidar[:, 1] - s["y"]
    off = np.abs((np.arctan2(ry, rx) - math.radians(s["yaw_deg"]) + math.pi) % (2 * math.pi) - math.pi)
    gap = np.hypot(rx, ry) - d
    near = (gap > -LIDAR_EXPLAINS) & (gap <= LIDAR_BEHIND.get(s.get("type"), LIDAR_EXPLAINS))
    return bool((near & (off <= math.radians(s.get("fov_deg", 0.0)) / 2)).any())


def clearances(points, headings, half_width=HALF_WIDTH):
    """clearance() for several headings at once (one pass over the points for all of them)."""
    p = as_points(points)
    h = np.asarray(headings, dtype=np.float64)
    if not len(p):
        return np.full(len(h), 3.0)
    hc, hs = np.cos(h), np.sin(h)
    x, y = p[:, 0:1], p[:, 1:2]
    along = x * hc + y * hs                        # N x headings
    side = np.abs(-x * hs + y * hc)
    return np.where((along > 0) & (side < half_width), along, 3.0).min(axis=0).clip(max=3.0)


def clearance(points, heading, half_width=HALF_WIDTH):
    """Free distance from the body centre along a heading, for a body ~0.7 m wide."""
    return float(clearances(points, [heading], half_width)[0])


SEARCH_WANT_M = 1.5       # m free ahead a search wants before it leaves, when it saw that much
SEARCH_RELAX = math.pi    # rad turned: then the first way out will do (what it saw may have moved)


def best_way_out(points, half_width, sees, step_deg=10):
    """(bearing, clearance) of the most open way among the bearings a sensor sees, all round
    (ties: the nearest to ahead, then the side with more room all told), or (None, 0.0) if it sees
    none. The last tie: -170 and +170 equally open behind it went to the first in the list, the
    right, towards what was on its right (2026-12-19 review)."""
    bearings = [math.radians(a) for a in range(-180 + step_deg, 181, step_deg)]
    seen = [b for b in bearings if sees(b)]
    if not seen:
        return None, 0.0
    c = clearances(points, seen, half_width)
    sides = lambda b: 1e-9 < abs(b) < math.pi - 1e-9          # ahead and straight behind: no side
    room = {sgn: sum(float(c[i]) for i in range(len(seen)) if sides(seen[i]) and math.copysign(1, seen[i]) == sgn)
            for sgn in (-1.0, 1.0)}
    side = lambda b: room[math.copysign(1, b)] if sides(b) else 0.0
    k = max(range(len(seen)), key=lambda i: (round(float(c[i]), 2), -abs(seen[i]), side(seen[i])))
    return seen[k], float(c[k])


INSIDE_MARGIN = 0.03      # m: just inside the circle (a wall it runs along at the edge) does not count


def corridor(cfg):
    """Half the width of the way a heading needs (m): as wide as what later stops R2, not only its
    feet. inside_ahead stops it at safety_radius - INSIDE_MARGIN and turn_room wants that much
    beside it; measured with half_width alone a post 0.36-0.40 m off the way counted as free, R2
    drove until it had it beside it and ended "boxed in" (review of 2026-12-19). With the body
    block only what is in its way stops it (in_the_way): its own width and the margin."""
    if cfg.get("body"):
        return way_half(cfg)
    return max(cfg.get("half_width", HALF_WIDTH), cfg.get("turn_room", 0.0), cfg["safety_radius"] - INSIDE_MARGIN)


def inside_ahead(points, radius, cone_deg=90):
    """The nearest point inside the safety circle and within cone_deg of ahead, or None. Driving
    forward would bring it closer; one behind or beside (a wall it runs along) does not stop R2."""
    p = as_points(points)
    x, y = p[:, 0], p[:, 1]
    d = np.hypot(x, y)
    hit = (x > 0) & (np.abs(np.arctan2(y, x)) <= math.radians(cone_deg)) & (d < radius - INSIDE_MARGIN)
    if not hit.any():
        return None
    i = np.flatnonzero(hit)[np.argmin(d[hit])]       # the first of the nearest, as before
    return (float(x[i]), float(y[i]), float(d[i]))


def way_half(cfg):
    """With the body block: half the width of what R2 keeps free straight ahead (m)."""
    return cfg["half_width"] + cfg["body"]["margin"]


def in_the_way(points, cfg, brake=0.0):
    """The nearest thing (x, y, distance) that stops R2 from driving forward, or None: what is inside the
    safety circle ahead or, with the body block, in the strip R2 is about to fill, up to the same
    distance ahead. What is already beside the outer feet is not in the way."""
    R = cfg["safety_radius"] + brake
    if not cfg.get("body"):
        return inside_ahead(points, R, cfg["safety_cone_deg"])
    p = as_points(points)
    x, y = p[:, 0], p[:, 1]
    hit = (x > cfg["body"]["feet_front"]) & (x < R - INSIDE_MARGIN) & (np.abs(y) < way_half(cfg) - INSIDE_MARGIN)
    if not hit.any():
        return None
    d = np.hypot(x, y)
    i = np.flatnonzero(hit)[np.argmin(d[hit])]
    return (float(x[i]), float(y[i]), float(d[i]))


SWING_KEEP = 0.03         # m kept between the body and things while it turns as it drives
SWING_LOOK_S = 0.5        # s looked ahead, plus what it takes to stop


def body_distance(x, y, cfg):
    """m from points (arrays) to R2's shape: the outer feet (one box, wheel to wheel) and the round body ahead."""
    b = cfg["body"]
    dx = np.maximum(np.maximum(x - b["feet_front"], -b["feet_back"] - x), 0.0)
    feet = np.hypot(dx, np.maximum(np.abs(y) - cfg["half_width"], 0.0))
    front = np.maximum(np.hypot(x - (b["front"] - b["front_half_width"]), y) - b["front_half_width"], 0.0)
    return np.minimum(feet, front)


def swing_free(points, v, w, cfg):
    """The turn (rad/s) R2 can make at v m/s without its body reaching anything: w, or as much of it as
    fits (half, a quarter, none); None when not even straight on fits. What is already nearer than
    SWING_KEEP only counts if it gets nearer. The front is 63 cm ahead of the axle: it swings sideways."""
    p = as_points(points)
    p = p[np.hypot(p[:, 0], p[:, 1]) < cfg["safety_radius"] + 1.0] if len(p) else p
    if not len(p):
        return w
    look = SWING_LOOK_S + abs(v) / (2 * cfg["brake_decel"])
    start = body_distance(p[:, 0], p[:, 1], cfg)
    for k in (1.0, 0.5, 0.25, 0.0) if w else (0.0,):
        ok = True
        for i in range(1, 6):
            t = look * i / 5
            a = w * k * t
            # where R2 will be: an arc
            cx, cy = (v * t, 0.0) if abs(a) < 1e-6 else (v * t * math.sin(a) / a, v * t * (1 - math.cos(a)) / a)
            c, s = math.cos(a), math.sin(a)
            dx, dy = p[:, 0] - cx, p[:, 1] - cy
            now = body_distance(c * dx + s * dy, -s * dx + c * dy, cfg)
            if ((now < SWING_KEEP) & (now < start - 1e-3) | (now <= 0) & (start > 0)).any():
                ok = False
                break
        if ok:
            return w * k
    return None


def curve_free(points, v0, w0, v, w, turn, cfg, step=0.2):
    """R2, now at (v0, w0), goes on at v m/s turning at w rad/s until it has turned `turn` rad, with its own
    ramps: nothing in its way nor nearer its shape than CURVE_KEEP all along. The way free ahead at the end
    (m), or None."""
    p = as_points(points)
    x = y = th = 0.0
    vi, wi, t = v0, w0, 0.0
    ax, aw = cfg["accel"], math.radians(cfg["turn_accel_deg"])
    start = body_distance(p[:, 0], p[:, 1], cfg) if len(p) else None
    q = p
    while abs(th) < abs(turn):
        vi, wi = ramp(vi, v, ax * step), ramp(wi, w, aw * step)
        th += wi * step
        x, y, t = x + vi * math.cos(th) * step, y + vi * math.sin(th) * step, t + step
        if t > 10.0:
            return None
        if not len(p):
            continue
        c, s = math.cos(th), math.sin(th)
        dx, dy = p[:, 0] - x, p[:, 1] - y
        q = np.column_stack((c * dx + s * dy, -s * dx + c * dy))
        near = body_distance(q[:, 0], q[:, 1], cfg)
        if ((near < CURVE_KEEP) & (near < start - 1e-3)).any() or in_the_way(q, cfg, braking(vi, cfg)) is not None:
            return None
    return clearance(q, 0.0, corridor(cfg))


TURN_KEEP = 0.05           # m: turning on the spot R2's shape comes no nearer than this to anything
TURN_LEAST = 0.25          # rad: with less than this free to a side it does not turn that way (R2 swings on a little)
TURN_STEP = math.radians(5)
TURN_RAMP = 0.65           # rad: with less than this free the turn is cut without a ramp (from 30 deg/s it is 22 deg)


CREEP = 0.25               # m forward for every rad it turns on the spot: one foot holds more than the other
                           # (2026-12-31: 45 turns, 21 cm each in the middle, 56 at most, nearly always forward)
CREEP_KEEP = 0.03          # m: a turn that creeps comes no nearer than this to anything
CREEP_LOOK = math.radians(90)
FLIP_S = 0.4               # s without room on the side it turns to before it changes sides: one bad scan is not a wall


def turn_creep(points, cfg):
    """(left, right) as turn_free, but going forward CREEP m a rad as it turns, up to CREEP_LOOK (pi: free that far)."""
    p = as_points(points)
    p = p[np.hypot(p[:, 0], p[:, 1]) < body_sweep(cfg) + CREEP_KEEP + 2 * CREEP] if len(p) else p
    if not len(p):
        return math.pi, math.pi
    a = np.arange(1, int(round(CREEP_LOOK / TURN_STEP)) + 1) * TURN_STEP
    c, s = np.cos(a)[:, None], np.sin(a)[:, None]
    start = body_distance(p[:, 0], p[:, 1], cfg)
    out = []
    for side in (1, -1):
        dx, dy = p[:, 0] - CREEP * s, p[:, 1] - side * CREEP * (1 - c)
        now = body_distance(c * dx + side * s * dy, -side * s * dx + c * dy, cfg)
        bad = ((now < CREEP_KEEP) & (now < start - 1e-3)).any(axis=1)
        out.append(float(np.argmax(bad)) * TURN_STEP if bad.any() else math.pi)
    return out[0], out[1]


def turn_free(points, cfg):
    """(left, right): how far R2 can turn on the spot each way (rad, pi at most) with its real shape before
    it comes nearer than TURN_KEEP to something. What is already nearer only counts if it gets nearer.
    2026-12-28: with turn_room's circle a chair leg 20 cm from its side kept it from turning away from it."""
    p = as_points(points)
    p = p[np.hypot(p[:, 0], p[:, 1]) < body_sweep(cfg) + TURN_KEEP] if len(p) else p
    if not len(p):
        return math.pi, math.pi
    a = np.arange(1, int(round(math.pi / TURN_STEP)) + 1) * TURN_STEP
    c, s = np.cos(a)[:, None], np.sin(a)[:, None]
    start = body_distance(p[:, 0], p[:, 1], cfg)
    out = []
    for side in (1, -1):
        now = body_distance(c * p[:, 0] + side * s * p[:, 1], -side * s * p[:, 0] + c * p[:, 1], cfg)
        bad = ((now < TURN_KEEP) & (now < start - 1e-3)).any(axis=1)
        out.append(float(np.argmax(bad)) * TURN_STEP if bad.any() else math.pi)
    return out[0], out[1]


def stop_cause(sensors, ranges, stops, scan_xy, pts, cfg, brake, floor_seen):
    """Which sensor stops R2 now and why (Decision.stopped_by), or None. When several do: a floor
    sensor first, then the front sensor deepest under its stop distance, then what is inside the
    safety circle ahead (or, less than search_near outside it, in the way). That last one is the
    lidar's if a lidar point is there, else the distance sensor's that sees it, else "memory": the
    obstacle memory keeps it and no sensor sees it now. stops: with the braking distance added."""
    for n, s in sensors.items():
        if is_floor(s) and n in floor_seen and n in ranges:
            why = floor_problem(s, ranges[n])
            if why:
                return {"sensor": n, "why": why, "reading": ranges[n], "limits": list(floor_limits(s))}
    close = [(ranges[n] - stops[n], n) for n, s in sensors.items()
             if not is_lidar(s) and not is_floor(s) and abs(s["yaw_deg"]) < 90
             and ranges.get(n) is not None and stops[n] > 0 and ranges[n] < stops[n]]
    if close:
        n = min(close)[1]
        return {"sensor": n, "why": "too close", "reading": ranges[n], "limits": stops[n]}
    R = cfg["safety_radius"] + brake

    def ahead(p):
        """(why, distance, limit) of the nearest of these points that holds it, or None."""
        hit = in_the_way(p, cfg, brake)
        if hit is not None:
            return "inside the safety circle", hit[2], R
        c = clearance(p, 0.0, cfg["half_width"])
        return ("too close", c, R + cfg["search_near"]) if c < R + cfg["search_near"] else None

    if ahead(pts) is None:
        return None
    lidar = next((n for n, s in sensors.items() if is_lidar(s)), "lidar")
    seen = [(lidar, () if scan_xy is None else scan_xy)]
    seen += [(n, points_from(None, {n: v}, sensors)) for n, v in ranges.items()]
    for n, p in seen + [("memory", pts)]:
        hit = ahead(p) if len(p) else None
        if hit is not None:
            return {"sensor": n, "why": hit[0], "reading": hit[1], "limits": hit[2]}
    return None


OPEN_LOOK = 2.5      # m: free further than this counts the same (Go forward and wandering)
OPEN_WEIGHT = 0.5    # 2.5 m free 30 deg off beats 1.2 m straight on (2026-12-19: it drove at the harder way)


def choose_heading(points, goal_bearing, cfg, allowed=None, goal_dist=None, prev=None):
    """The heading (-90..+90 deg, 10 deg steps) that best mixes 'towards the goal' and 'free'.
    allowed(heading) -> bool leaves out the headings no sensor looks along (0.0, 0.0 if none is).
    goal_dist (m, Go to a point): what lies further than the goal plus its safety circle does not
    count against a heading; without it a goal near a wall looked blocked by that wall behind it
    and the droid circled round the goal until it gave up. prev (rad, relative to the droid): the
    heading chosen last time; leaving it costs heading_switch_cost per half turn, so between two
    equal ways out it keeps the one it took instead of swapping sides tick by tick."""
    switch = cfg.get("heading_switch_cost", 0.0) if prev is not None else 0.0
    margin = cfg["safety_radius"] + cfg["slow_from"]
    if goal_dist is not None:
        margin = min(margin, goal_dist + cfg["safety_radius"])
    best = None
    offsets = [o for o in range(-90, 91, 10) if allowed is None or allowed(math.radians(o))]
    clear = clearances(points, [math.radians(o) for o in offsets], corridor(cfg))   # one pass
    for o, c in zip(offsets, clear):
        h = math.radians(o)
        c = float(c)
        cost = abs(wrap(h - goal_bearing)) / math.pi + (max(0.0, margin - c) * 2.5) + abs(o) / 900
        if goal_dist is None:      # no point to reach (Go forward, wandering): the freer way wins
            cost += OPEN_WEIGHT * (OPEN_LOOK - min(c, OPEN_LOOK)) / OPEN_LOOK
        if switch:
            cost += switch * abs(wrap(h - prev)) / math.pi
        if best is None or cost < best[2]:
            best = (h, c, cost)
    return (0.0, 0.0) if best is None else (best[0], best[1])


# ---------- the navigator ----------

@dataclass
class Decision:
    v: float = 0.0
    w: float = 0.0
    state: str = "idle"
    why: str = ""
    heading: float | None = None      # relative to the droid
    tries: int = 0
    events: list = field(default_factory=list)
    stops: dict = field(default_factory=dict)
    hard_stop: bool = False           # stop now: the node cuts the forward speed without a ramp
    lost: list = field(default_factory=list)   # sensors that went silent and stop it
    open: list = field(default_factory=list)   # wandering: [(heading in odom, clearance m)] -90..90 deg (item 9)
    stopped_by: dict | None = None    # the sensor an obstacle stop comes from (stop_cause)
    floor: dict = field(default_factory=dict)  # {floor sensor: [low, high]} m: the readings it takes as floor
    turn_quick: bool = False          # a tight curve: the node ramps the turn TIGHT_RAMP times faster
    retrace: bool = False             # backing up over its own steps: with nothing looking behind it may
    no_turn: bool = False             # the node cuts the turn down to w at once, without a ramp (no room for more)


def reaction_time(sensors):
    """s before the filter believes something new ahead: 3 readings (RangeFilter) of every HC-SR04
    in turn, 40 ms each. 0 without sonars (the ToFs and the lidar are much faster)."""
    n = sum(1 for s in sensors.values() if s.get("type") == "hcsr04")
    return 3 * n * SONAR_SLOT_S


def reaction_of(cfg, sensors):
    """nav.yaml's reaction_s, or the automatic one when it is null."""
    r = cfg.get("reaction_s")
    return reaction_time(sensors) if r is None else float(r)


def turn_room(pts, room=TURN_ROOM):
    """True when nothing is within room (nav.yaml turn_room) of the centre (no points: room). One numpy pass over
    the N x 2 points instead of a Python loop over them (NAV-13)."""
    pts = np.asarray(pts, dtype=float)
    if not len(pts):
        return True
    return bool(np.hypot(pts[:, 0], pts[:, 1]).min() > room)


TURN_ONLY_V = 0.03        # m/s: turning while slower than this ahead is turning on the spot


# standing still (or turning) on purpose, even with something near: no sensor stopped it
NOT_AN_OBSTACLE = ("holding", "no request", "nav2", "going", "avoiding", "forward")


class Navigator:
    def __init__(self, cfg, sensors, hw=None):
        """hw: profile.nav_settings() of this hardware (None: the Pi 4's)."""
        self.cfg, self.sensors = cfg, sensors
        hw = hw or PI4_SETTINGS
        # what only the sonars / ToF saw (item 8), and the bridge's calibration (the node keeps it up
        # to date): both last for the navigator's life, not one try
        self.memory = ObstacleMemory(hw["memory_size_m"], hw["memory_cell_m"], cfg["memory_s"])
        self.drops = DropMemory(hw["memory_size_m"], hw["memory_cell_m"])
        self.lidar_memory = LidarMemory(hw["memory_size_m"], hw["memory_cell_m"])   # used with the body block
        self.units = BridgeUnits()
        self.pts = np.empty((0, 2))    # everything around (this step's _sense: sensors and memories)
        self.search_back = False       # this search already turned back once
        self.room = True               # it can turn on the spot, one way at least (this step's _sense)
        self.turn_free = (math.pi, math.pi)   # rad free to the left and to the right, on the spot
        self.turn_creep = (math.pi, math.pi)  # ...going forward a little as it turns, as it really does
        self.no_side = None            # since when the side it searches to has no room (FLIP_S)
        self.goal = None
        self.goal_source = "odom"      # "odom" (set_goal), "map" (set_path_goal, light tier) or "nav2"
        self.remaining = math.inf      # map goal: m of planned path still to go (the progress watchdog's distance)
        self.final = False             # map goal: the goal is the plan's end, not a carrot on the way
        self.path_t = -math.inf        # when the last map goal came
        self.localized_ok = False      # map_nav's last word: localized on the map; none yet = not localized
        self.localized_t = -math.inf
        self.request_allowed = False   # the node's nav2_request_allowed: Nav2's requests may drive
        self.request = None            # (time, v, w) of Nav2's last velocity request
        self.nav2_ladder = RecoveryLadder(cfg["recover_wait_s"], cfg["reverse_max"], cfg["reverse_speed"])
        self.nav2_block_at = None      # (x, y) of the last safety stop of a Nav2 request (the try count's place)
        self.nav2_gave_up = False      # gave_up comes from Nav2's tries: a new goal, route or mode lifts it
        self.nav2_tier = False         # the node runs the nav2 tier (Patrol's route is Nav2's, not the wander's)
        self.map_held = False          # nav2 tier: map_nav holds Patrol's route (idle after a cancel or a give-up)
        self.plan_blocked = None       # why plan goals are ignored (a cancel, a give-up in goto) until a new goal
        self.map_arrived = None        # (time, (x, y)) of the last map goal reached (a late carrot is not a new goal)
        self.gave_up = None            # the reason, while stopped after giving up
        self.wander_give_ups = 0       # Patrol / Free roam: give-ups in a row (a full search turn, or no room to turn)
        self.give_up_at = None         # (x, y) of the last of them
        self.dt = 0.1                  # s since the previous step
        self.last_push = (-math.inf, 0)  # (time, search side) of the last search after a push the lidar caught
        self.prev_auto = False
        self._reset_try_state()
        self.tries = 0
        self.last_t = None
        self.last_obstacle = -1e9
        self.cause = None              # stop_cause() of this step (None: it did not look, or nothing stops it)
        self.floor_seen = set()        # floor sensors that have given a reading since start-up
        self.forward_th = None         # Go forward: the heading it travels along (odom), or None
        self.wandering = False         # Patrol / Free roam: Go forward on the wander node's course, at wander.max_speed
        self.exploring = False         # Explore: Go to a point at explore.max_speed
        self.low, self.low_new = {}, {}    # Explore: cell -> readings of something low there; -> (last read, x, y), said
        self.hold = False              # the wander node wants the feet still (looking round, saying hello)
        self.detour_until = -math.inf  # wandering: until then the way out of a search wins over the head's course
        self.brake = 0.0               # m it needs to stop at the speed it goes now
        self.speed = 0.0               # m/s the feet are doing now (step's speed)
        self.tight = False             # going round a tight curve: slow, on one foot
        self.roll_from = None          # (x, y) where it began to roll out of a turn on the spot, until it turns
        self.roll_last = None          # ...the last one
        self.trail = []                # [(time, x, y, th)]: where it has just been, for _steps_back
        self.back = None               # (x, y, m, side, since): going back over its own steps, to turn that way
        self.jam_rolled = 0            # the jams it already answered rolling out
        self.jam_side = 0              # the way the feet last pushed to turn, 1 left -1 right (/foot/loop), 0 unknown
        self.w_out = 0.0               # rad/s R2 turns at now, from its last two headings
        self.turn_at = None            # (time, heading) of the last step
        self.odom_quality = None       # /odom/quality: None = unknown (no check), "commands_only" or "scan_matched"
        self.slip = False              # the feet are told to turn and the IMU sees no turn
        self.jams = self.turn_jams = 0   # times in a row the feet pushed hard and R2 did not move / turn (/foot/loop)
        self.jam_turned = False        # already turning the other way because of it
        self.progress = ScanProgress()
        self.seen = np.empty((0, 2))   # _sense's points without the memory's (ScanProgress)
        self._sees = lambda b: False   # set every step: does a reporting sensor look along bearing b

    def _no_progress(self, now):
        """Pushing without getting anywhere, seen by the lidar: only checked when /odom comes from the
        commands alone or the feet slip (with rf2o, /odom itself shows it is not moving). Judged on
        what the sensors see now (_sense's self.seen), not on the obstacle memory: its points are
        fixed in odom and would seem to come closer as that odom claims motion."""
        if self.odom_quality != "commands_only" and not self.slip:
            return False
        if self.progress.update(now, max(0.0, self.speed), clearance(self.seen, 0.0, self.cfg["half_width"])):
            self.progress.reset()
            return True
        return False

    def _reset_try_state(self):
        self.prev_heading_odom = None  # the heading chosen last tick, in odom (heading hysteresis)
        self.had_intruder = False      # something was inside the circle ahead last tick
        self.sudden_until = -math.inf  # stays still until then for something that just appeared
        self.sudden_skip = False       # ...and then backs up without the ladder's own wait
        self.phase = None
        self.turn_dir = 0
        self.free_t = 0.0              # s with the front clear while turning away
        self.backed = 0.0
        self.waited = 0.0
        self.was_blocked = False
        self.best_d = math.inf
        self.best_t = None
        self.try_d = math.inf          # the closest it had been to the goal at the last failed try
        self.closest = math.inf        # the closest it has been to the goal
        self.searching = False         # Go forward: turning slowly to find a way out
        self.search_need = 0.0         # m free ahead the search wants before it leaves (the open way it saw)
        self.search_min = 0.0          # rad it must turn before a way out counts (the way it was pushing is not one)
        self.search_dir = 0
        self.turned = 0.0              # rad turned while searching
        self.last_th = None
        self.curve_th = None           # Go forward: the way (odom) it is going round to, without stopping
        self.curve_side = 0
        self.back = self.roll_from = None
        self.tight = False
        self.moved_at = None           # Go forward: (time, x, y) of the last 0.15 m of progress
        self.ladder = RecoveryLadder(self.cfg["recover_wait_s"], self.cfg["reverse_max"], self.cfg["reverse_speed"])
        self.ladder_again = -math.inf  # until then a new block skips the ladder (it just ended)
        self.stuck_counted = False     # this "no room to turn" already counted as a give-up
        self.ladder_stuck = False      # the ladder started because it was not getting anywhere: it runs to its end
        self.ladder_push = False       # ...because it pushed something the sensors miss: then turn away 45 deg
        if hasattr(self, "progress"):
            self.progress.reset()

    def set_goal(self, x, y):
        self.forward_th = None
        self.goal = (x, y)
        self.goal_source = "odom"
        self.plan_blocked = None       # a new goal: the plan's goals count again
        self.gave_up = None
        self.nav2_gave_up = False
        self.tries = 0
        self._reset_try_state()

    def set_odom_goal(self, x, y, goto):
        """/nav/goal in odom (the user's click while R2 is not localized). In Go to a point it replaces
        any map goal: map_nav's goals (one in flight, or an old goal's once localized again) stay out
        until a new map goal, route or mode (allow_plan_goals). In Patrol the route goes on."""
        self.set_goal(x, y)
        if goto:
            self.plan_blocked = PLAN_REPLACED

    def set_path_goal(self, now, x, y, remaining_m, final):
        """A goal from the map plan (map_nav, in odom): a carrot on the path, or its end when final.
        The first one (after another kind of goal, or none) starts like set_goal; the next ones only
        move the goal on, keeping the tries and the try's state. remaining_m: path still to go.
        Ignored after a cancel or a give-up in goto (plan_blocked) until allow_plan_goals or set_goal,
        and while Nav2 drives (request_allowed)."""
        if self.plan_blocked or self.request_allowed:
            return
        if self.goal is None and self.map_arrived is not None and now - self.map_arrived[0] < REPEAT_ARRIVAL_S \
                and math.hypot(x - self.map_arrived[1][0], y - self.map_arrived[1][1]) < self.cfg["goal_tolerance"]:
            return                     # the goal just reached, sent again before map_nav heard: not a new one
        if self.goal_source != "map" or self.goal is None:
            self.set_goal(x, y)
            self.goal_source = "map"
        self.goal = (x, y)
        self.remaining, self.final, self.path_t = remaining_m, bool(final), now

    def set_velocity_request(self, now, v, w):
        """Nav2's velocity (/nav2/cmd_vel), only while request_allowed: then it drives, through the
        same safety as the rest (_step_nav2). Otherwise ignored: a stray Nav2 command never takes over
        Go forward, Free roam or follow. Refused too while a cancel or a give-up holds (plan_blocked,
        gave_up): only what lifts them on the light tier (a new goal, route or mode) lets Nav2 drive again."""
        if not self.request_allowed or self.plan_blocked or self.gave_up:
            return
        if self.goal_source != "nav2":
            self.goal, self.forward_th, self.tries = None, None, 0
            self._reset_try_state()
            self.nav2_ladder.stop()
            self.nav2_block_at = None
            self.goal_source = "nav2"
        self.request = (now, v, w)

    def nav2_gate(self, allowed, held):
        """The node's verdict each tick: allowed = Nav2's requests may drive (nav2_request_allowed),
        held = R2 got lost while Nav2 drove (nav2_hold_lost). Holds, lets go of Nav2, or hands it the feet."""
        if held:
            self.hold_request()
        elif self.goal_source == "nav2" and not allowed:
            self.clear_request()                     # Nav2 no longer drives: its last request goes
        elif allowed and not self.request_allowed:
            self.nav2_take_over()
        self.request_allowed = allowed

    def nav2_take_over(self):
        """Nav2 takes over (a map goal, or Patrol's route once localized): no wander course or old goal
        drives meanwhile. A give-up that is not Nav2's (an odom goal's, the wander's) goes, as set_goal
        lifts it on the light tier; Nav2's own give-up latch and a cancel (plan_blocked) stay."""
        self.cancel()
        if not self.nav2_gave_up:
            self.gave_up = None
            self.tries = 0

    def hold_request(self):
        """Nav2 may no longer drive because R2 is lost on the map (nav2_hold_lost): its request goes, but
        goal_source stays "nav2", so the step stops hard ("localization lost") and no wander takes over.
        A recovery ladder under way stops too: found again, R2 does not back up without Nav2 asking."""
        self.request = None
        self.nav2_ladder.stop()

    def clear_request(self):
        """Forget Nav2's request (no longer allowed, another mode, autonomous off, a cancel): it stops."""
        self.request = None
        self.nav2_ladder.stop()
        if self.goal_source == "nav2":
            self.goal_source = "odom"

    def cancel_by_user(self):
        """/nav/cancel: stop, and keep map_nav's plan goals out until the user gives a new goal."""
        self.cancel()
        self.plan_blocked = PLAN_CANCELLED

    def allow_plan_goals(self):
        """A new goal on the map, a new route or another mode: the plan's goals count again (and Nav2's,
        after it gave up)."""
        self.plan_blocked = None
        self._lift_nav2_give_up()

    def _lift_nav2_give_up(self):
        if self.nav2_gave_up:
            self.gave_up, self.nav2_gave_up = None, False

    def set_localized(self, now, ok):
        """map_nav's /map_nav/localized: ok = it knows where R2 is on the map."""
        self.localized_ok, self.localized_t = bool(ok), now

    def localized_at(self, now):
        """Localized, and map_nav said so recently (an old word, from a map_nav that died, is lost)."""
        return self.localized_ok and now - self.localized_t <= LOCALIZED_STALE

    def start_forward(self, th):
        """Go forward: drive along heading th (odom), steering round things; boxed in, turn
        slowly to find a way out and carry on that way; a full turn with none: give up."""
        # Nav2's give-up latch outlives a fresh course: only a new goal, route or mode lifts it
        self.goal, self.tries = None, 0
        self.gave_up = self.gave_up if self.nav2_gave_up else None
        self._reset_try_state()
        self.forward_th = th

    def steer(self, th, hold):
        """Patrol and Free roam: travel along th (odom), Go forward's way. Not going (just switched on,
        or it gave up after a full turn): set off. While it turns to find a way out it keeps doing
        that; the new course counts once it is out. hold: feet still. On the nav2 tier, while Nav2's
        give-up latch or map_nav's hold of the route stands (a cancel, a give-up), no course is taken:
        R2 stays still until a new goal, route or mode."""
        if self.nav2_tier and (self.nav2_gave_up or self.map_held):
            self.forward_th = None
            self.hold = bool(hold)
            return
        if self.forward_th is None:
            if self.wandering and self.wander_give_ups >= WANDER_GIVE_UP_AFTER:
                self.gave_up = WANDER_STOPPED      # boxed in for good: still until the mode is switched
                self.hold = bool(hold)
                return
            self.start_forward(th)
        elif not self.searching and (self.last_t is None or self.last_t >= self.detour_until):
            self.forward_th = th
        self.hold = bool(hold)

    def _prev_rel(self, th):
        """Last tick's heading relative to the droid now (None the first time)."""
        return None if self.prev_heading_odom is None else wrap(self.prev_heading_odom - th)

    @property
    def reaction(self):
        """s: nav.yaml's reaction_s, or automatic from the sonars in use (reaction_time)."""
        return reaction_of(self.cfg, self.sensors)

    def on_mode_change(self):
        """Another mode (or the same switched on again): give-ups start from 0."""
        self.wander_give_ups, self.give_up_at = 0, None
        self.memory.clear()
        self.drops.clear()
        self.low, self.low_new = {}, {}
        if self.gave_up == WANDER_STOPPED:
            self.gave_up = None
        self._lift_nav2_give_up()

    def _count_give_up(self, pose):
        """A give-up in Patrol / Free roam: the third in a row stops it until the mode changes."""
        if not self.wandering:
            return
        self.wander_give_ups += 1
        self.give_up_at = (pose[0], pose[1])
        if self.wander_give_ups >= WANDER_GIVE_UP_AFTER:
            self.forward_th = None
            self.gave_up = WANDER_STOPPED

    def cancel(self):
        self.goal = None
        self.forward_th = None
        self.hold = False
        self.clear_request()
        self._reset_try_state()

    def reconfigure(self, cfg=None, sensors=None):
        self.cfg = cfg or self.cfg
        if sensors is not None and sensors != self.sensors:
            self.drops.clear()
            self.lidar_memory.clear()
            self.memory.clear()        # each sensor owns a memory bit by its place in the list
        self.sensors = self.sensors if sensors is None else sensors   # {} = every sensor ignored

    def _front(self):
        return [n for n, s in self.sensors.items() if not is_lidar(s) and not is_floor(s) and abs(s["yaw_deg"]) < 90]

    def _rear(self):
        return next((n for n, s in self.sensors.items() if not is_lidar(s) and not is_floor(s) and abs(s["yaw_deg"]) > 150), None)

    def _rear_free(self, pts, ranges, stops):
        """Backing up needs something looking behind (a rear sensor or a lidar that sees there) and
        nothing there: without a view behind it does not back up, it stops and turns instead."""
        rear = self._rear()
        rear_d = ranges.get(rear) if rear else None
        return bool(self._sees(math.pi) and clearance(pts, math.pi, self.cfg["half_width"]) > self.cfg["half_width"] + REAR_ROOM
                    and (rear is None or rear not in ranges or rear_d is None or rear_d > max(stops.get(rear, 0), 0.2)))

    def _open_dirs(self, pts, th):
        """Free roam's head picks courses with this: how far it is free along each of OPEN_RELS, in odom.
        A way no sensor looks along counts as UNKNOWN_CLEAR, not as free."""
        c = clearances(pts, OPEN_RELS, self.cfg["half_width"])
        return [(wrap(th + rel), float(c[k]) if self._sees(rel) else UNKNOWN_CLEAR) for k, rel in enumerate(OPEN_RELS)]

    def _remember(self, now, pose, scan_xy, ranges):
        """Obstacle memory (item 8): keep what only a sonar / ToF saw, then give back all it keeps.
        A sensor that now sees past what it put there takes it back (free)."""
        if pose is None or self.cfg["memory_s"] <= 0:
            return None
        keep = self.cfg["memory_s"]                          # it may change from the console
        self.memory.decay_s = min(keep, EXPLORE_MEMORY_S) if self.exploring else keep
        views = []
        for k, (n, s) in enumerate(self.sensors.items()):
            if is_lidar(s) or n not in ranges:
                continue
            bit, v = 1 << k, ranges[n]
            if is_floor(s):
                # its beam passes over low things nearer than where it meets the floor: it never frees
                if v is not None and floor_problem(s, v) == "something low" and not lidar_explains(scan_xy, s, v):
                    self.memory.add(now, pose, points_from(None, {n: v}, self.sensors), bit)
                    self._low(now, pose, s, v * math.cos(math.radians(s["pitch_deg"])))
                continue
            if v is None:
                # a ToF with no echo sees nothing up to its range; a sonar's lost echo says nothing
                if s["type"] != "vl53l0x" or not s.get("range_max"):
                    continue
                v = s["range_max"]
            elif not lidar_explains(scan_xy, s, v):
                self.memory.add(now, pose, points_from(None, {n: v}, self.sensors), bit)
                if v <= LOW_READ_M:
                    self._low(now, pose, s, v)
            views.append((bit, s["x"], s["y"], math.radians(s["yaw_deg"]), math.radians(s.get("fov_deg", 0.0)) / 2, v))
        self.memory.free(pose, views)
        return self.memory.points(now, pose)

    def _low(self, now, pose, s, d):
        """Explore: one reading of something the lidar does not see, along the middle of the sensor's cone (the
        obstacle memory keeps the whole cone: right to stop for, but on a map it closes doors)."""
        if not self.exploring:
            return
        a = math.radians(s["yaw_deg"])
        x, y = s["x"] + d * math.cos(a), s["y"] + d * math.sin(a)
        c, si = math.cos(pose[2]), math.sin(pose[2])
        x, y = pose[0] + c * x - si * y, pose[1] + si * x + c * y
        k = (math.floor(x / 0.1), math.floor(y / 0.1))
        self.low[k] = self.low.get(k, 0) + 1
        if self.low[k] >= LOW_TIMES:
            self.low_new[k] = (now, *self.low_new.get(k, (now, x, y))[1:])

    def low_points(self, now):
        """What only the distance sensors found lately, [(x, y), ...] in odom: Explore's plan goes round it
        (the lidar, so the map, does not know it is there). For LOW_SEND_S after its last reading, not
        once: map_nav cannot place it until R2 is localized. Seen again later, it is said again."""
        for k in [k for k, p in self.low_new.items() if now - p[0] > LOW_SEND_S]:
            del self.low_new[k], self.low[k]
        return [p[1:] for p in self.low_new.values()]

    def _sense(self, now, scan_xy, ranges, stops, d, pose=None):
        """What is around: obstacle points (base_link), the front or floor sensor that says
        stop (or None) and, for a floor sensor, why. Adds the "obstacle" event to d. With a pose,
        the obstacle memory adds what the sonars and ToF saw a moment ago and no longer see."""
        front = self._front()
        # no echo before a floor sensor's first reading is the filter starting up, not a drop
        self.floor_seen.update(n for n, s in self.sensors.items() if is_floor(s) and ranges.get(n) is not None)
        pts = self.seen = points_from(scan_xy, ranges, self.sensors)
        kept = self._remember(now, pose, scan_xy, ranges)
        if kept is not None and len(kept):
            pts = np.vstack((pts, kept))
        drops = self.drops.see(now, pose, self.sensors, ranges, self.floor_seen)
        if len(drops):
            pts = np.vstack((pts, drops))
        if self.cfg.get("body"):
            beside = self.lidar_memory.see(now, pose, next((s for s in self.sensors.values() if is_lidar(s)), None), scan_xy)
            if len(beside):
                pts = np.vstack((pts, beside))
        self.pts = pts
        if self.cfg.get("body"):
            self.turn_free, self.turn_creep = turn_free(pts, self.cfg), turn_creep(pts, self.cfg)
            self.room = max(self.turn_free) >= TURN_LEAST
        else:
            self.room = turn_room(pts, self.cfg["turn_room"])
            self.turn_free = self.turn_creep = (math.pi, math.pi) if self.room else (0.0, 0.0)
        self.cause = stop_cause(self.sensors, ranges, stops, scan_xy, pts, self.cfg, self.brake, self.floor_seen)
        too_close = next((n for n in front if ranges.get(n) is not None and stops[n] > 0 and ranges[n] < stops[n]), None)
        floor_why = None
        if too_close is None:
            for n, s in self.sensors.items():
                # no echo before the first reading is the filter starting up, not a drop
                if is_floor(s) and n in self.floor_seen and n in ranges and floor_problem(s, ranges[n]):
                    too_close, floor_why = n, floor_problem(s, ranges[n])
                    break
        near = min((ranges[n] for n in front if ranges.get(n) is not None), default=math.inf)
        if near < self.cfg["slow_from"] and now - self.last_obstacle >= OBSTACLE_QUIET:
            self.last_obstacle = now
            d.events.append("obstacle")
        return pts, too_close, floor_why

    def _limits(self):
        cfg = self.cfg
        wm = min(math.radians(cfg["max_turn_deg"]), cfg["max_turn_power"] / self.units.turn_per_radps)
        vmax = min(cfg["max_speed"], cfg["max_drive_power"] / self.units.drive_per_mps)
        if self.wandering:
            vmax = min(vmax, cfg["wander"]["max_speed"])
        if self.exploring:
            vmax = min(vmax, cfg["explore"]["max_speed"])
        return wm, vmax

    def _can_turn(self, side):
        """Room to turn on the spot to that side (+ left, - right)?"""
        k = 0 if side > 0 else 1
        if self.turn_free[k] < TURN_LEAST:
            return False
        # it goes forward as it turns: not that way if that takes it to something, unless the other one is no better
        return self.turn_creep[k] >= TURN_LEAST or max(self.turn_creep) < TURN_LEAST

    def _way_out_to(self, side, pts):
        """Is there a way out, that it sees and can turn to, on that side?"""
        need = self.cfg["safety_radius"] + self.cfg["search_free"]
        best, clear = best_way_out(pts, corridor(self.cfg), lambda b: b * side > 0 and self._sees(b) and self._within_turn(b))
        return best is not None and clear >= need

    def _within_turn(self, b):
        """Can it turn on the spot as far as this bearing (the short way)?"""
        return abs(b) <= self.turn_free[0 if b >= 0 else 1]

    def _curve(self, pts, th, heading, clear):
        """With the body block: (v, w) to go round to a freer way without stopping, or None. By hand R2 is
        driven like that (2026-12-29: 0.5 m/s, turning as it rolls with half the power); on the spot, on an
        uneven floor, its feet drag sideways: jerks, slips and up to 39 cm off its place."""
        cfg, half = self.cfg, corridor(self.cfg)
        if not cfg.get("body") or self.speed < 0.05 and self.curve_th is None:
            self.curve_th = None
            return None
        wm, vmax = self._limits()
        ahead = clearance(pts, 0.0, half)
        if self.curve_th is not None:
            turn = wrap(self.curve_th - th)
            if abs(turn) <= CURVE_DONE or math.copysign(1, turn) != self.curve_side:
                self.curve_th, self.forward_th = None, th       # there: straight on along it
                if self.wandering:
                    self.detour_until = self.last_t + WANDER_DETOUR_S      # as after a search
                return None
        else:
            R = cfg["safety_radius"]
            if min(clear, ahead) >= R + CURVE_AHEAD:
                return None
            best, best_clear = best_way_out(pts, half, lambda b: self._sees(b) and CURVE_MIN <= abs(b) <= CURVE_MAX)
            if best is None or best_clear < min(clear, ahead) + CURVE_GAIN:
                return None
            turn, self.curve_side = best, math.copysign(1, best)
        for k in () if self.tight and self.curve_th is not None else CURVE_SPEEDS:
            v, w = max(k * vmax, min(vmax, CURVE_LEAST)), math.copysign(wm, turn)
            end = curve_free(pts, self.speed, self.w_out, v, w, turn, cfg)
            if end is not None and end >= cfg["safety_radius"] + cfg["search_free"]:
                self.curve_th, self.tight = wrap(th + turn), False
                return v, w
        if self.curve_th is not None:              # it does not fit as wide as it was going: tighter, not stopping
            got = self._tight_free(pts, turn)
            if got is not None:
                self.tight = True
                return got[1], math.copysign(wm, turn)
        self.curve_th, self.tight = None, False
        return None

    def _tight_free(self, pts, turn):
        """(free way at the end, v) of a tight curve of `turn` rad from the speed it has now, or None."""
        cfg = dict(self.cfg, turn_accel_deg=TIGHT_SURE * self.cfg["turn_accel_deg"])
        wm, vmax = self._limits()
        for v in TIGHT_SPEEDS:
            end = curve_free(pts, self.speed, self.w_out, min(v, vmax), math.copysign(wm, turn), turn, cfg)
            if end is not None and end >= cfg["safety_radius"] + cfg["search_free"]:
                return end, min(v, vmax)
        return None

    def _tighten(self, pts, th):
        """Rolling and the way ahead closes: round a tight curve instead of stopping to turn on the spot. (v, w) or
        None when none is free. 2026-12-31: 22 of the 36 stops of 8 runs were that one, 12 ended in a jam, and in 25
        of 27 a curve did fit."""
        if not self.cfg.get("body") or self.speed < 0.05:
            return None
        best = None
        for turn in TIGHT_TURNS:
            for side in (1, -1):
                got = self._tight_free(pts, side * turn) if self._sees(side * turn) else None
                if got is not None:
                    rank = (round(min(got[0], SEARCH_WANT_M), 1), -turn, side * self.w_out)
                    if best is None or rank > best[0]:
                        best = (rank, side, turn, got[1])
        if best is None:
            return None
        self.curve_side, self.curve_th, self.tight = best[1], wrap(th + best[1] * best[2]), True
        self.searching, self.turned, self.last_th, self.search_dir = False, 0.0, None, 0
        self.moved_at = self.prev_heading_odom = None
        return best[3], best[1] * self._limits()[0]

    def _roll(self, pts, pose, avoid=0):
        """With the body block: set off round a gentle curve to a freer way instead of turning on the spot, or
        False when no curve is free. By hand 31 of 33 turns began rolling; on its own 60 of 65 turns begun
        rolling went well and 19 of 33 begun standing did not move (2026-12-31). avoid: the side that jammed
        (taken only if the other one is not free)."""
        cfg = self.cfg
        if not cfg.get("body") or not self._sees(0.0):
            return False
        need = cfg["safety_radius"] + cfg["search_free"]
        if clearance(pts, 0.0, corridor(cfg)) < cfg["safety_radius"] + ROLL_ROOM + ROLL_FIRST:
            return False
        wm, vmax = self._limits()
        v, best = min(vmax, max(CURVE_SPEEDS[-1] * vmax, CURVE_LEAST)), None
        c0 = as_points(pts) - (ROLL_FIRST, 0.0) if len(pts) else pts         # from where it will begin to turn
        for turn in ROLL_TURNS:
            for side in (1, -1):
                if not self._sees(side * turn):
                    continue
                end = curve_free(c0, v, 0.0, v, side * wm, side * turn, cfg)
                if end is not None and end >= need:
                    rank = (side != avoid, round(min(end, SEARCH_WANT_M), 1), -turn)
                    if best is None or rank > best[0]:
                        best = (rank, side, turn)
        if best is None:
            return False
        self.curve_side, self.curve_th, self.tight = best[1], wrap(pose[2] + best[1] * best[2]), False
        self.roll_from = self.roll_last = (pose[0], pose[1])
        self.searching, self.turned, self.last_th, self.search_dir = False, 0.0, None, 0
        self.moved_at = self.prev_heading_odom = None
        self.ladder.stop()
        return True

    def _steps_back(self, now, pose):
        """Metres straight behind that R2 itself has just left (RETRACE_M at most): the only way back it takes with
        nothing looking there."""
        x, y, th = pose
        c, s = math.cos(th), math.sin(th)
        free = 0.0
        for t, px, py, pth in reversed(self.trail):
            along, off = c * (px - x) + s * (py - y), -s * (px - x) + c * (py - y)
            if now - t > RETRACE_S or abs(off) > RETRACE_OFF or abs(wrap(pth - th)) > RETRACE_TURN:
                break
            free = max(free, -along)
        return min(free, RETRACE_M)

    def _rolled_here(self, pose):
        """It already began to roll out about here: once is enough, then on the spot."""
        return self.roll_last is not None and math.hypot(pose[0] - self.roll_last[0], pose[1] - self.roll_last[1]) < ROLL_AGAIN

    def _pivot(self, pts, th, heading, clear):
        """With the body block: the way it would take closes soon and another one is freer: True, and the
        search for a way out starts now, while there is still room to turn (2026-12-28: it drove straight at
        what it had seen from 8 m, stopped 10 cm from it and could not turn any more)."""
        cfg, half = self.cfg, corridor(self.cfg)
        if not cfg.get("body") or not self.room:
            return False
        R, ahead = cfg["safety_radius"], clearance(pts, 0.0, half)
        if not (clear < R + PIVOT_AHEAD or (abs(heading) > PIVOT_TURN and ahead < R + PIVOT_SEE)):
            return False
        best, best_clear = best_way_out(pts, half, lambda b: self._sees(b) and self._within_turn(b))
        if best is None or best_clear < min(clear, ahead) + PIVOT_GAIN or abs(best) < math.radians(15):
            return False
        self.moved_at = self.prev_heading_odom = None
        self.searching, self.search_back, self.turned, self.last_th = True, False, 0.0, th
        self.search_dir = 1 if best >= 0 else -1
        # finish the turn it decided: the way ahead looks as free as before it started, and it went on and
        # turned again by turns (2026-12-29: 6 s without moving, 12 changes)
        self.search_need, self.search_min = min(best_clear, SEARCH_WANT_M), min(PIVOT_FINISH * abs(best), PIVOT_FINISH_MAX)
        return True

    def _step_forward(self, now, pose, scan_xy, ranges, stops, d):
        """Go forward: one decision (see start_forward)."""
        cfg = self.cfg
        if not self._sees(0.0):
            d.state, d.why, d.hard_stop = "no data", NO_VIEW_AHEAD, True
            return d
        th = pose[2]
        pts, too_close, floor_why = self._sense(now, scan_xy, ranges, stops, d, pose)
        if self.wandering:
            d.open = self._open_dirs(pts, th)
        R = cfg["safety_radius"]
        wm, vmax = self._limits()
        if self.hold and not self.searching:
            self.moved_at = None                   # standing still on purpose is not being stuck
            d.state, d.why = "holding", "looking around"
            return d
        x0, y0 = pose[0], pose[1]
        if not self.trail or math.hypot(x0 - self.trail[-1][1], y0 - self.trail[-1][2]) >= 0.01:
            self.trail = self.trail[-60:] + [(now, x0, y0, th)]
        if self.back is not None:
            bx, by, far, side, since = self.back
            gone = math.hypot(x0 - bx, y0 - by)
            if gone < far and now - since < BACK_S:
                d.v, d.retrace = -cfg["reverse_speed"], True
                d.w = side * wm if gone >= far / 2 and self._can_turn(side) else 0.0
                d.state, d.heading, d.why = "backing up", math.pi, "the turn jams: a few cm back over its own steps to free it"
                return d
            self.back = None                       # rolling: the turn goes on from here
            self.moved_at = self.prev_heading_odom = self.curve_th = None
            self.searching, self.search_back, self.turned, self.last_th = True, True, 0.0, th
            self.search_dir, self.search_need, self.search_min = side, R + cfg["search_free"], 0.0
        if not self.turn_jams:
            self.jam_turned, self.jam_rolled = False, 0
        elif self.turn_jams > self.jam_rolled and too_close is None and self._roll(pts, pose, self.jam_side):
            self.jam_rolled, self.jam_turned = self.turn_jams, True
        elif self.turn_jams > self.jam_rolled and cfg["allow_reverse"] and self._steps_back(now, pose) >= 0.05:
            # no curve is free: a few cm back over its own steps, and it turns as it rolls
            side = -self.jam_side if self.jam_side and self._can_turn(-self.jam_side) else self.jam_side or self.search_dir
            self.back = (x0, y0, self._steps_back(now, pose), side, now)
            self.jam_rolled, self.jam_turned = self.turn_jams, True
        elif not self.searching and not self.jam_turned and self.jam_side and self._can_turn(-self.jam_side):
            # going round in a curve the feet slip: look for a way out turning the other way (2026-12-31: it kept
            # trying the same way until it gave up)
            self.moved_at = self.prev_heading_odom = self.curve_th = None
            self.searching, self.search_back, self.turned, self.last_th = True, False, 0.0, th
            self.search_dir, self.jam_turned = -self.jam_side, True
            self.search_need, self.search_min = R + cfg["search_free"], 0.0
        if self.searching:
            d.hard_stop = True                     # turning on the spot: no rolling on meanwhile
            if self.last_th is not None:
                self.turned += abs(wrap(th - self.last_th))
            self.last_th = th
            need = self.search_need if self.turned < SEARCH_RELAX else R + cfg["search_free"]
            if (self.turned >= self.search_min and too_close is None
                    and in_the_way(pts, cfg, self.brake) is None
                    and clearance(pts, 0.0, corridor(cfg) if cfg.get("body") else cfg["half_width"]) >= max(need, R + cfg["search_free"])):
                # a way out straight ahead: carry on along it (wandering: for a while, whatever the head says)
                self.searching, self.turned, self.last_th, self.search_dir = False, 0.0, None, 0
                self.forward_th = th
                if self.wandering:
                    self.detour_until = now + WANDER_DETOUR_S
            elif self.turned >= 2 * math.pi:
                self.gave_up = "no way out after a full turn: stopped"
                self.forward_th = None
                self._reset_try_state()
                self._count_give_up(pose)
                d.state, d.why = "gave up", self.gave_up
                d.events.append("give_up")
                return d
            elif (self.turn_jams and not self.jam_turned and self.jam_side in (0, self.search_dir)
                    and self._can_turn(-self.search_dir)):
                # the feet slip or R2 is caught that way: free it by turning the other way
                self.search_dir, self.jam_turned, self.search_min = -self.search_dir, True, 0.0
                d.w = cfg["search_turn"] * wm * self.search_dir
                d.state, d.heading, d.why = "searching", 0.0, "the feet push and R2 does not turn: turning the other way"
                return d
            elif (cfg.get("body") and not self._can_turn(self.search_dir)
                    and now - (self.no_side if self.no_side is not None else now) < FLIP_S):
                # no room that way, all of a sudden: still a moment and look again (2026-12-31: a single reading made it
                # leave the way out it was turning to and go in between two things on the other side)
                self.no_side = now if self.no_side is None else self.no_side
                d.state, d.heading, d.why = "searching", 0.0, "no room to turn that way: looking again"
                return d
            elif (cfg.get("body") and not self._can_turn(self.search_dir) and cfg["allow_reverse"]
                    and not self._way_out_to(-self.search_dir, pts) and self._steps_back(now, pose) >= 0.05):
                # and no way out on the other side: out the way it came in
                self.back, self.no_side = (x0, y0, self._steps_back(now, pose), self.search_dir, now), None
                d.state, d.heading, d.why = "searching", 0.0, "no way out to either side: back over its own steps"
                return d
            elif not self._can_turn(self.search_dir) and self._can_turn(-self.search_dir) and not self.search_back:
                # something is in the way of the turn: the other way round, once
                self.search_dir, self.search_back = -self.search_dir, True
                d.w = cfg["search_turn"] * wm * self.search_dir
                d.state, d.heading, d.why = "searching", 0.0, "no more room to turn that way: turning the other way"
                return d
            elif not self._can_turn(self.search_dir):
                # something came inside the room to turn: no more turning. Below: wait, back up if it can,
                # and search again once there is room
                self.searching, self.turned, self.last_th, self.search_dir = False, 0.0, None, 0
                d.hard_stop = False
            else:
                self.no_side = None
                side = "left" if self.search_dir > 0 else "right"
                d.w = cfg["search_turn"] * wm * self.search_dir
                d.state, d.heading = "searching", 0.0
                d.why = f"boxed in: turning {side} slowly to find a way out ({math.degrees(self.turned):.0f} of 360 deg)"
                if too_close:
                    d.why = f"STOP: {too_close}{': ' + floor_why if floor_why else ''}; " + d.why
                return d
        want = wrap(self.forward_th - th)
        if (self.wandering and abs(want) > math.radians(cfg["search_wide_deg"]) and too_close is None and self.room
                and in_the_way(pts, cfg, self.brake) is None):
            # a new course well off to a side or behind: turn to it on the spot, the way the head chose
            self.moved_at = None
            if self.ladder.active:                 # the new course is the way out: no more waiting/backing up
                self.ladder.stop()
                self.ladder_again = now + LADDER_AGAIN_S
                self.ladder_stuck = self.ladder_push = False
            d.hard_stop = True
            d.w = cfg["search_turn"] * wm * (1 if want > 0 else -1)
            d.state, d.heading, d.why = "turning", want, "turning to the new course"
            return d
        heading, clear = choose_heading(pts, want, cfg, self._sees, prev=self._prev_rel(th))
        self.prev_heading_odom = wrap(th + heading)
        # boxed in, the only way is well off to a side, or not getting anywhere: search slowly
        x, y = pose[0], pose[1]
        if self.give_up_at is not None and math.hypot(x - self.give_up_at[0], y - self.give_up_at[1]) >= WANDER_FREED_M:
            self.wander_give_ups, self.give_up_at = 0, None      # it got out: the count starts again
        if self.moved_at is None or math.hypot(x - self.moved_at[1], y - self.moved_at[2]) >= 0.15:
            self.moved_at = (now, x, y)
        latched = self.ladder.active and self.ladder_stuck   # straight ahead may look free: it is not
        pushing = self._no_progress(now) or (latched and self.ladder_push)
        stuck = now - self.moved_at[0] > cfg["forward_stuck_s"] or pushing or latched or self.jams >= 2
        intruder = in_the_way(pts, cfg, self.brake)
        if intruder is not None and not self.had_intruder and too_close is None and cfg["sudden_wait_s"] > 0:
            # something just stepped in front (a person walking past): stay still a moment
            self.sudden_until, self.sudden_skip = now + cfg["sudden_wait_s"], True
        self.had_intruder = intruder is not None
        if intruder is not None and too_close is None and now < self.sudden_until:
            self.moved_at = None
            d.hard_stop, d.state, d.why = True, "waiting", "something appeared ahead: waiting"
            return d
        curve = self._curve(pts, th, heading, clear) if too_close is None and intruder is None and not stuck and not self.ladder.active else None
        if curve is None:
            self.roll_from = None
        else:
            d.v, d.w = curve
            if self.roll_from is not None:         # from standing: rolling first, then the turn
                if math.hypot(x - self.roll_from[0], y - self.roll_from[1]) < ROLL_FIRST:
                    d.w = 0.0
                else:
                    self.roll_from = None
            d.turn_quick = self.tight
            d.heading = wrap(self.curve_th - th)
            d.state, d.why = "forward", f"going round to a freer way ({math.degrees(d.heading):+.0f} deg)"
            return d
        if too_close is None and intruder is None and not stuck and not self.ladder.active and self._pivot(pts, th, heading, clear):
            tight = self._tighten(pts, th)
            if tight is not None:
                (d.v, d.w), d.turn_quick = tight, True
                d.heading, d.state = wrap(self.curve_th - th), "forward"
                d.why = f"going round to a freer way ({math.degrees(d.heading):+.0f} deg)"
                return d
            if not self._rolled_here(pose) and self._roll(pts, pose):
                d.v, d.w = max(CURVE_SPEEDS[-1] * vmax, min(vmax, CURVE_LEAST)), 0.0
                d.heading, d.state = wrap(self.curve_th - th), "forward"
                d.why = f"going round to a freer way ({math.degrees(d.heading):+.0f} deg)"
                return d
            d.hard_stop = True
            d.w = cfg["search_turn"] * wm * self.search_dir
            d.state, d.heading, d.why = "searching", 0.0, "the way ahead closes: turning on the spot to a free way"
            return d
        if (too_close is not None or clear < R + cfg["search_near"] or abs(heading) > math.radians(cfg["search_wide_deg"]) or stuck
                or intruder is not None):
            d.hard_stop = True
            # first wait a moment and back up a little (if it can see behind and may), then search
            if not self.ladder.active and now >= self.ladder_again:
                self.ladder = RecoveryLadder(cfg["recover_wait_s"], cfg["reverse_max"], cfg["reverse_speed"])
                # not getting anywhere: waiting does not help, it backs up at once
                self.ladder_stuck, self.ladder_push = stuck, pushing
                # it already waited for what appeared ahead: straight to backing up
                self.ladder.start(now, skip_wait=stuck or self.sudden_skip)
                self.sudden_skip = False
            if self.ladder.active:
                rung = self.ladder.step(now, self.dt, False, cfg["allow_reverse"] and self._rear_free(pts, ranges, stops))
                if rung is not None:
                    self.moved_at = None
                    d.v, d.hard_stop, d.state, d.why = rung.v, rung.hard_stop, rung.state, rung.why
                    if rung.v < 0:
                        d.heading = math.pi
                    return d
                self.ladder_again = now + LADDER_AGAIN_S
                pushing = pushing or self.ladder_push
                self.ladder_stuck = self.ladder_push = False
            # nothing may come closer than TURN_ROOM while it turns on the spot: then it does not turn
            if not self.room:
                self.moved_at = None
                if not self.stuck_counted:
                    self.stuck_counted = True
                    d.events.append("blocked")
                    self._count_give_up(pose)
                d.w = 0.0
                d.state, d.why = "stuck", "boxed in with no room to turn: stopped"
                if self.gave_up == WANDER_STOPPED:
                    d.state, d.why = "gave up", WANDER_STOPPED
                return d
            self.moved_at = None
            self.prev_heading_odom = None          # after the search it picks its way afresh
            self.searching, self.search_back, self.turned, self.last_th = True, False, 0.0, th
            self.search_need = 0.0                 # set below when it saw a better way
            # pushing something the sensors do not see: straight ahead looks free, so it must turn away first
            self.search_min = SEARCH_MIN_AFTER_PUSH if pushing else 0.0
            if intruder is not None and abs(math.atan2(intruder[1], intruder[0])) > math.radians(30):
                self.search_dir = -1 if intruder[1] > 0 else 1   # away from what is inside the circle, to a side
            elif pushing and now - self.last_push[0] < PUSH_SAME_SIDE_S:
                # pushed something it cannot see again soon after: turning back would face it again
                self.search_dir = self.last_push[1]
            else:
                # the most open way it sees all round, not only +-60 deg (2026-12-19: it turned into
                # the harder way); it then wants that much room ahead before it leaves
                best, best_clear = best_way_out(pts, corridor(cfg), lambda b: self._sees(b) and self._within_turn(b))
                if best is None:
                    self.search_dir = 1 if clearance(pts, math.radians(60), cfg["half_width"]) >= clearance(pts, math.radians(-60), cfg["half_width"]) else -1
                else:
                    self.search_dir = 1 if best >= 0 else -1
                    self.search_need = min(best_clear, SEARCH_WANT_M)
            if not self._can_turn(self.search_dir):
                self.search_dir = -self.search_dir
            if pushing:
                self.last_push = (now, self.search_dir)
            d.events.append("blocked")
            d.w = cfg["search_turn"] * wm * self.search_dir
            d.state, d.heading = "searching", 0.0
            d.why = f"blocked{' by ' + too_close if too_close else ''}: turning slowly to find a way out"
            return d
        if self.ladder.active:                     # the way ahead opened while it waited or backed up
            self.ladder.step(now, self.dt, True, False)
            self.ladder_again = now + LADDER_AGAIN_S
        self.stuck_counted = False
        self.sudden_until, self.sudden_skip = -math.inf, False
        slow = lambda dist: max(0.0, min(1.0, (dist - R) / cfg["slow_from"]))   # noqa: E731
        d.v = vmax * min(slow(clear), side_slow(pts, heading, cfg)) * max(0.0, math.cos(heading))
        d.w = max(-wm, min(wm, 1.0 * heading))
        d.heading = heading
        d.state = "forward"
        d.why = "going forward" if abs(wrap(heading - want)) <= math.radians(12) else "going forward, steering round an obstacle"
        return d

    def _step_nav2(self, now, pose, scan_xy, ranges, stops, d):
        """Nav2's last velocity request, through the same safety as goto: lost on the map or no fresh
        request is a hard stop; the speed caps, the safety circle and cone, the sensors' stops, the room
        to turn and the view behind all apply; it slows down near things as goto does. A request stopped
        by something ahead counts a try and runs the recovery ladder (wait, then back up) to its end
        before Nav2 drives again, even if the way looks clear meanwhile (a low thing under the beams, or
        one the memory forgot); past give_up_after tries it gives up until a new goal, route or mode."""
        cfg = self.cfg
        if self.gave_up:
            d.state, d.why, d.hard_stop = "gave up", self.gave_up, True
            return d
        if not self.localized_at(now):
            d.state, d.hard_stop = "localization lost", True
            d.why = "STOP: lost on the map: not following Nav2 until it finds itself again"
            return d
        pts, too_close, floor_why = self._sense(now, scan_xy, ranges, stops, d, pose)
        if self.nav2_ladder.active:
            rung = self.nav2_ladder.step(now, self.dt, False, cfg["allow_reverse"] and self._rear_free(pts, ranges, stops))
            if rung is not None:
                d.v, d.w, d.state, d.hard_stop = rung.v, 0.0, rung.state, True
                d.why = f"{rung.why} (Nav2 waits)"
                d.heading = math.pi if rung.v < 0 else 0.0
                return d
        t, v, w = self.request if self.request is not None else (-math.inf, 0.0, 0.0)
        if now - t > REQUEST_STALE or not (math.isfinite(v) and math.isfinite(w)):
            d.state, d.hard_stop = "no request", True
            d.why = f"STOP: no velocity from Nav2 for {REQUEST_STALE:.1f} s"
            return d
        wm, vmax = self._limits()
        w = max(-wm, min(wm, w))
        v = max(-cfg["reverse_speed"], min(vmax, v))   # backing up no faster than the light tier does
        R = cfg["safety_radius"]
        clear = clearance(pts, 0.0, cfg["half_width"])
        state, why = "nav2", "following Nav2"
        blocked = False
        if v > 0:
            intruder = in_the_way(pts, cfg, self.brake)
            if too_close is not None or intruder is not None or clear < R + self.brake:
                blocked = True
                v, d.hard_stop, state = 0.0, True, "stop"
                if too_close is not None:
                    why = f"STOP: {too_close}{': ' + floor_why if floor_why else ''} (Nav2 asked to go ahead)"
                else:
                    why = "keeping the safety circle clear (Nav2 asked to go ahead)"
        if blocked and not self.was_blocked:
            if self._nav2_try(pose, d):
                self.was_blocked = True
                return d                                 # gave up
        self.was_blocked = blocked
        if w != 0 and not self.room:
            d.state, d.hard_stop = "stuck", True
            d.why = "Nav2 asked to turn: no room to turn"
            return d
        if v < 0 and not self._rear_free(pts, ranges, stops):
            v, d.hard_stop, state = 0.0, True, "stop"
            why = "STOP: no free view behind (Nav2 asked to back up)"
            self.cause = None                            # what is ahead is not what stops it
        if v > 0:
            v = min(v, vmax * max(0.0, min(1.0, (clear - R) / cfg["slow_from"])))
        d.v, d.w, d.state, d.why = v, w, state, why
        return d

    def _nav2_try(self, pose, d):
        """A Nav2 request just stopped by something ahead: one more try (from 1 again once R2 got
        WANDER_FREED_M away from the last stop), the ladder starts; past give_up_after: gives up.
        Returns True when it gave up (d says so)."""
        here = (pose[0], pose[1])
        far = self.nav2_block_at is None or math.hypot(here[0] - self.nav2_block_at[0],
                                                       here[1] - self.nav2_block_at[1]) >= WANDER_FREED_M
        self.tries = 1 if far else self.tries + 1
        self.nav2_block_at = here
        d.tries = self.tries
        cfg = self.cfg
        if self.tries > cfg["give_up_after"]:
            n = cfg["give_up_after"]
            self.gave_up = f"could not get past after {n} {'tries' if n > 1 else 'try'}: stopped until a new goal"
            self.nav2_gave_up = True
            self.tries, self.nav2_block_at = 0, None
            self.nav2_ladder.stop()
            d.state, d.why, d.hard_stop, d.v, d.w = "gave up", self.gave_up, True, 0.0, 0.0
            d.events.append("give_up")
            return True
        d.events.append("blocked")
        self.nav2_ladder = RecoveryLadder(cfg["recover_wait_s"], cfg["reverse_max"], cfg["reverse_speed"])
        self.nav2_ladder.start(self.last_t if self.last_t is not None else 0.0)
        return False

    def step(self, now, pose, scan_xy, ranges, auto_on, speed=0.0, lost=()):
        """See _step. Whatever it decides, it never drives forward with nothing looking ahead nor
        backwards with nothing looking behind: it stops. Nor does it turn on the spot with something
        inside turn_room: checked at every step, a foot sweeps round while it turns."""
        self._sees = lambda b: sees(self.sensors, b, scan_xy is not None, ranges)   # noqa: E731
        if pose is not None and not all(math.isfinite(v) for v in pose):
            pose = None          # a NaN pose is no odometry: it stops (it threw from the obstacle memory before)
        self.cause, self.room, self.pts = None, True, np.empty((0, 2))
        self.turn_free = self.turn_creep = (math.pi, math.pi)
        d = self._step(now, pose, scan_xy, ranges, auto_on, speed, lost)
        d.floor = floor_bands(self.sensors)
        if d.v <= 0 and d.state not in NOT_AN_OBSTACLE:
            d.stopped_by = self.cause
        for blind, why in ((d.v > 0 and not self._sees(0.0), NO_VIEW_AHEAD), (d.v < 0 and not d.retrace and not self._sees(math.pi), NO_VIEW_BEHIND)):
            if blind:
                d.v, d.hard_stop, d.why = 0.0, True, why
        if d.v < TURN_ONLY_V and min(self.turn_free) < TURN_RAMP:
            d.no_turn = True                       # also what is left of the last turn's ramp
            if d.w != 0 and not (self.room and self._can_turn(d.w)):
                d.w = 0.0
                if d.v < 1e-3:                     # (it was not backing up either: that asks for no turn)
                    d.hard_stop = True
                    if d.state == "stop":          # a sensor stopped it: keep saying which
                        d.why = d.why.split(", turning ")[0] + ", no room to turn on the spot"
                    else:
                        d.state, d.why = "stuck", "something too close to turn on the spot: stopped"
        if self.cfg.get("body") and abs(d.v) >= TURN_ONLY_V:
            w = swing_free(self.pts, d.v, d.w, self.cfg)
            if w is None and d.v > 0:
                d.v, d.w, d.hard_stop, d.no_turn = 0.0, 0.0, True, True
                d.state, d.why = "stop", "STOP: something would touch the body"
            elif w != d.w:
                d.w, d.no_turn = w or 0.0, True     # at once: what is left of the last turn's ramp would swing it too
        return d

    def _step(self, now, pose, scan_xy, ranges, auto_on, speed=0.0, lost=()):
        """One decision. pose: (x, y, th) in odom, or None with no odometry. scan_xy: lidar points
        in base_link, or None when the lidar is silent. ranges: {name: metres | None (sees
        nothing)} for the sensors that are reporting. lost: sensors that reported and went silent:
        a front or floor sensor or the lidar among them stops it. speed: what the feet are doing
        now (m/s): sensors and lidar stop it earlier by the distance it needs to brake."""
        dt = 0.1 if self.last_t is None else max(0.0, min(0.5, now - self.last_t))
        self.last_t = now
        cfg = self.cfg
        stops = stop_distances(self.sensors, cfg)
        brake = braking(max(0.0, speed), cfg)
        self.brake = brake
        self.dt = dt
        self.speed = speed
        if pose is not None:
            if self.turn_at is not None and 0.02 <= now - self.turn_at[0] <= 0.5:
                self.w_out = 0.6 * self.w_out + 0.4 * wrap(pose[2] - self.turn_at[1]) / (now - self.turn_at[0])
            self.turn_at = (now, pose[2])
        # a front sonar also needs the way R2 covers before the filter believes what it sees (it waits
        # for its turn in the ring); a ToF reads every few ms, its lag is nothing at these speeds
        react = max(0.0, speed) * self.reaction
        for n in self._front():
            if stops.get(n):
                stops[n] += brake + (react if self.sensors[n].get("type") == "hcsr04" else 0.0)
        d = Decision(tries=self.tries, stops=stops)
        if auto_on and not self.prev_auto:
            d.events.append("auto_on")
        self.prev_auto = auto_on
        if not auto_on:
            d.state, d.why = "manual", "autonomous mode off: the controller drives"
            return d
        moving = self.forward_th is not None or self.goal is not None or self.goal_source == "nav2"
        front = self._front()
        gone = [n for n in lost if n in self.sensors
                and (is_lidar(self.sensors[n]) or is_floor(self.sensors[n]) or n in front)]
        if moving and gone:
            d.state, d.hard_stop, d.lost = "sensor lost", True, gone
            d.why = f"STOP: {', '.join(gone)} stopped reporting: not moving without {'it' if len(gone) == 1 else 'them'}"
            return d
        if moving and pose is None:
            d.state, d.hard_stop = "no odom", True
            d.why = "no odometry (/odom): it would not know where it goes"
            return d
        if self.goal_source == "nav2":
            return self._step_nav2(now, pose, scan_xy, ranges, stops, d)
        if self.forward_th is None and self.goal is not None and self.goal_source == "map":
            # a goal from the map plan only while map_nav says it knows where R2 is, and plans still come
            if not self.localized_at(now):
                d.state, d.hard_stop = "localization lost", True
                d.why = "STOP: lost on the map: waiting to find itself again"
                return d
            if now - self.path_t > PATH_STALE:
                d.state, d.hard_stop = "no plan", True
                d.why = f"STOP: no plan from map_nav for {PATH_STALE:.0f} s: not moving towards an old goal"
                return d
        if self.forward_th is not None:
            return self._step_forward(now, pose, scan_xy, ranges, stops, d)
        if self.goal is None:
            d.state = "gave up" if self.gave_up else "idle"
            d.why = self.gave_up or self.plan_blocked or "no goal: press Goal and mark a point on the map (Setup → Motion)"
            d.hard_stop = bool(self.gave_up)
            return d
        if not self._sees(0.0):
            d.state, d.why, d.hard_stop = "no data", NO_VIEW_AHEAD, True
            return d

        x, y, th = pose
        gx, gy = self.goal
        gd = math.hypot(gx - x, gy - y)
        on_map = self.goal_source == "map"
        pd = self.remaining if on_map else gd      # progress is judged on what is left of the path
        if gd < cfg["goal_tolerance"] and (not on_map or self.final):   # a carrot on the way is never "arrived"
            self.map_arrived = (now, self.goal) if on_map else None
            self.goal, self.tries = None, 0
            self._reset_try_state()
            d.state, d.why, d.tries = "arrived", "goal reached", 0
            d.events.append("arrived")
            return d
        want = wrap(math.atan2(gy - y, gx - x) - th)
        pts, too_close, floor_why = self._sense(now, scan_xy, ranges, stops, d, pose)
        heading, clear = choose_heading(pts, want, cfg, self._sees, goal_dist=gd, prev=self._prev_rel(th))
        self.prev_heading_odom = wrap(th + heading)

        R = cfg["safety_radius"]
        wm, vmax = self._limits()
        w = max(-wm, min(wm, 1.0 * heading))
        # slower the closer things are: fully for what is in the way, partly for what is beside it
        slow = lambda dist: max(0.0, min(1.0, (dist - R) / cfg["slow_from"]))   # noqa: E731
        v = vmax * min(slow(clear), side_slow(pts, heading, cfg)) * max(0.0, math.cos(heading))
        state = "avoiding" if abs(wrap(heading - want)) > math.radians(12) else "going"
        why = ("steering round an obstacle" if state == "avoiding" else "heading for the goal") + f", {pd:.2f} m to go"
        intruder = in_the_way(pts, cfg, brake)
        blocked = too_close is not None or clear < R + brake or intruder is not None

        self.closest = min(self.closest, pd)
        # progress watchdog: going round in circles, stuck in a corner or wandering away from the
        # goal while steering round things counts as a try too
        if self.best_t is None or pd < self.best_d - 0.15:
            self.best_d, self.best_t = pd, now
        stuck = now - self.best_t > cfg["stuck_after_s"] or pd > self.best_d + DRIFT_AWAY or self._no_progress(now)
        if stuck:
            self.best_d, self.best_t = pd, now
        if (blocked and not self.was_blocked) or stuck:
            # brushing past a table blocks it briefly again and again while it gets closer:
            # only count tries that come without real progress since the previous one (closer
            # than it had ever been then: wandering off and coming back is not progress)
            self.tries = 1 if self.try_d - pd >= PROGRESS_RESETS else self.tries + 1
            self.try_d = self.closest
            if self.tries > cfg["give_up_after"]:
                n = cfg["give_up_after"]
                self.gave_up = f"could not get past after {n} {'tries' if n > 1 else 'try'}: stopped until a new goal"
                if self.goal_source == "map" and not self.wandering:
                    self.plan_blocked = self.gave_up   # goto: map_nav's next carrot is not a new goal (Patrol skips the waypoint)
                self.goal = None
                self._reset_try_state()
                d.state, d.why, d.tries, d.hard_stop = "gave up", self.gave_up, self.tries, True
                d.events.append("give_up")
                self.tries = 0
                return d
            d.events.append("blocked")
        self.was_blocked = blocked
        d.tries = self.tries

        # when blocked: a sequence that runs to its end before heading for the goal again
        see_back = self._sees(math.pi)
        rear_free = self._rear_free(pts, ranges, stops)
        if blocked and self.phase is None:
            mode = cfg["on_blocked"]
            self.phase = "reverse" if mode == "reverse" and cfg["allow_reverse"] else ("wait" if mode == "wait" else "turn")
        if self.phase == "wait":
            if blocked and self.waited < cfg["wait_max_s"]:
                self.waited += dt
                d.state, d.heading, d.hard_stop = "waiting", heading, True
                d.why = f"blocked: waiting {cfg['wait_max_s'] - self.waited:.1f} s for the way to clear"
                return d
            self.phase, self.waited = ("turn" if blocked else None), 0.0
        if self.phase == "reverse":
            if self.backed < cfg["reverse_max"] and rear_free and cfg["allow_reverse"]:
                self.backed += cfg["reverse_speed"] * dt
                d.v, d.state, d.heading, d.hard_stop = -cfg["reverse_speed"], "reversing", math.pi, True
                d.why = f"backing up {self.backed * 100:.0f} of {cfg['reverse_max'] * 100:.0f} cm"
                return d
            self.phase, self.backed, self.free_t = "turn", 0.0, 0.0
        if self.phase == "turn":
            if not self.turn_dir:
                if intruder is not None:           # away from what is inside the circle
                    self.turn_dir = -1 if intruder[1] > 0 else 1
                else:
                    self.turn_dir = 1 if clearance(pts, math.radians(60), cfg["half_width"]) >= clearance(pts, math.radians(-60), cfg["half_width"]) else -1
                if not self._can_turn(self.turn_dir) and self._can_turn(-self.turn_dir):
                    self.turn_dir = -self.turn_dir
            if blocked or self.free_t < cfg["free_s"]:
                self.free_t = 0.0 if blocked else self.free_t + dt
                d.hard_stop = blocked
                side = "left" if self.turn_dir > 0 else "right"
                v = 0.0 if blocked else min(v, vmax * 0.5)
                w = 0.7 * wm * self.turn_dir
                state = "stop" if too_close else "turning"
                if floor_why:
                    why = f"STOP: {too_close}: {floor_why} ahead, turning {side}"
                elif too_close:
                    why = f"STOP: {too_close} reads {ranges[too_close]:.2f} m < {stops[too_close]:.2f} m, turning {side}"
                elif intruder is not None:
                    why = f"keeping the safety circle clear: something {intruder[2]:.2f} m away ahead, turning {side}"
                else:
                    why = f"turning {side} until the way is clear"
                if cfg["on_blocked"] == "reverse" and cfg["allow_reverse"] and not see_back:
                    why += " (no sensor looks behind: not backing up)"
            else:
                self.phase, self.turn_dir, self.free_t = None, 0, 0.0
        d.v, d.w, d.state, d.why, d.heading = v, w, state, why, heading
        return d
