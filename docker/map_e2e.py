# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""End-to-end check of the map (run by map_bench.sh, with the sim and the sensor poses running; the sim's
odometry drifts). This script starts and stops slam.launch.py and nav.launch.py itself, because step 4
restarts them in another slam mode.

1. room "rooms", slam:=mapping, the odometry drifting 2 deg/m
2. a tour of 4 goals in odom (the map is built on the way)
3. /map_nav/cmd save e2e -> maps/e2e.posegraph and .data exist, and e2e.start.json (where the map started)
4. slam and nav restarted with slam:=localize map:=e2e, the sim's R2 back at its start -> /map_nav/state
   loc "ok" within 20 s + the profile's map_update_interval (the match needs the first /map, which
   slam_toolbox may publish only that late)
5. a goal on the map at (2.5, 1.5) -> "arrived", and the true pose (/sim/world) within 0.35 m of it
6. a route of 3 points -> map_nav takes it and saves it with the map (localizing), route_i goes 0, 1, 2, 0
7. a kidnap: the sim's R2 put down 1.5 m away -> within KIDNAP_S (LocalizationWatch's bad_s + 1 s) the
   navigator is stopped (v 0, a hard stop: "localization lost" or "no plan"), the safety requirement, and
   /map_nav/state loc is "lost" (bad_s of bad matches plus a match period, when map->odom does not jump)
Prints PASS/FAIL per step and ALL PASS at the end (exit 1 on the first failure).
"""
import glob
import json
import math
import os
import signal
import subprocess
import sys
import time

import rclpy
from geometry_msgs.msg import PoseStamped
from nav_msgs.msg import Odometry
from rclpy.qos import DurabilityPolicy, QoSProfile
from std_msgs.msg import Bool, String

from r2_nav.localization import LocalizationWatch
from r2_nav.route_core import load_route
from r2_nav.slam_plan import read_start, slam_plan
from r2_sensors.hardware import capabilities, detect_profile
from r2_sim.world import World, blocked_move

OUT = os.environ.get("OUT", "/tmp/map_bench")
MAPS = os.path.expanduser("~/.config/ros2d2/maps")
MAP = "e2e"
TOUR = [(-1.0, 1.2), (1.5, 1.2), (3.0, 2.0), (1.2, 2.2)]     # odom; left room, the door, the top right room
GOAL = (2.5, 1.5)                                            # map
ROUTE = [(1.0, 1.0), (3.0, 2.2), (-1.5, 1.0)]                # map; the last one back through the door
KIDNAP_M = 1.5
# what slam.launch.py resolves for localize on this machine's profile
MAP_UPDATE_S = float(slam_plan("localize", "/x", True, capabilities(detect_profile()))[0]["params"][1]["map_update_interval"])
LOC_OK_S = 20.0 + MAP_UPDATE_S
KIDNAP_S = LocalizationWatch().bad_s + 1.0                   # the watch's bad streak plus the match period and slack
HARD_STOPS = ("localization lost", "no plan")                # the navigator's stops for a map goal it cannot trust

rclpy.init()
n = rclpy.create_node("map_e2e")
seen = {"connected": False, "auto": False, "state": {}, "mn": {}, "odom": None, "world": None}
latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
n.create_subscription(Bool, "/r2/auto_mode", lambda m: seen.update(auto=m.data), latched)
n.create_subscription(Bool, "/mega/connected", lambda m: seen.update(connected=m.data), latched)
n.create_subscription(String, "/nav/state", lambda m: seen.update(state=json.loads(m.data)), 10)
n.create_subscription(String, "/map_nav/state", lambda m: seen.update(mn=json.loads(m.data)), 10)
n.create_subscription(String, "/sim/world", lambda m: seen.update(world=json.loads(m.data)), latched)


def _on_odom(m):
    q = m.pose.pose.orientation
    seen["odom"] = (m.pose.pose.position.x, m.pose.pose.position.y,
                    math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z)))


n.create_subscription(Odometry, "/odom", _on_odom, 10)
cmd = n.create_publisher(String, "/sim/world_cmd", 10)
goal = n.create_publisher(PoseStamped, "/nav/goal", 10)
map_cmd = n.create_publisher(String, "/map_nav/cmd", 10)
launched = {}


# ---------- the launches this script owns ----------
def start(name, *args):
    log = open(os.path.join(OUT, f"{name}.log"), "a", encoding="utf-8")
    log.write(f"\n===== ros2 launch {' '.join(args)}\n")
    log.flush()
    launched[name] = subprocess.Popen(["ros2", "launch", *args], stdout=log, stderr=subprocess.STDOUT,
                                      start_new_session=True)      # its own group: launch + its nodes


def stop(name):
    p = launched.pop(name, None)
    if p is None:
        return
    for sig, sec in ((signal.SIGTERM, 8), (signal.SIGKILL, 3)):
        try:
            os.killpg(p.pid, sig)
        except ProcessLookupError:
            return
        try:
            p.wait(sec)
            return
        except subprocess.TimeoutExpired:
            pass


def stop_all(*_):
    for name in list(launched):
        stop(name)


def start_slam_and_nav(mode, name=""):
    slam = ["r2_nav", "slam.launch.py", f"slam:={mode}"] + ([f"map:={name}"] if name else [])
    start("slam", *slam)
    start("nav", "r2_nav", "nav.launch.py", "dead_reckoning:=false", "map_nav:=true", f"slam:={mode}",
          *([f"map:={name}"] if name else []))         # "map:=" alone is refused by ros2 launch


# ---------- helpers ----------
def wait(cond, sec):
    end = time.time() + sec
    while time.time() < end:
        rclpy.spin_once(n, timeout_sec=0.1)
        if cond():
            return True
    return False


def step(name, ok):
    print(("PASS " if ok else "FAIL ") + name, flush=True)
    if not ok:
        mn = {k: seen["mn"].get(k) for k in ("state", "why", "loc", "match", "pose_map", "route_i", "slam", "map")}
        print("  nav:", {k: seen["state"].get(k) for k in ("state", "why", "v", "goal", "goal_source", "mode")},
              "\n  map_nav:", mn, "\n  true:", true_pose(), "odom:", seen["odom"], flush=True)
        stop_all()
        sys.exit(1)


def world_cmd(**kw):
    cmd.publish(String(data=json.dumps(kw)))


def press(what):
    world_cmd(op="press", what=what)


def true_pose():
    return None if seen["world"] is None else seen["world"]["pose"]


def send_goal(frame, x, y):
    g = PoseStamped()
    g.header.frame_id = frame
    g.pose.position.x, g.pose.position.y = float(x), float(y)
    goal.publish(g)


def state():
    return seen["state"].get("state")


def kidnap_spot(pose):
    """A free spot KIDNAP_M away from pose, behind a wall if there is one (the scan then cannot match)."""
    w = World.from_json(json.dumps(seen["world"]))
    x, y, th = pose
    spots = []
    for k in range(24):
        a = 2 * math.pi * k / 24
        px, py = x + KIDNAP_M * math.cos(a), y + KIDNAP_M * math.sin(a)
        if blocked_move(w, (px, py, th)):
            continue
        walled = w.cast(x, y, a, KIDNAP_M, lambda d: 0.2) is not None
        spots.append((not walled, k, px, py))
    return min(spots)[2:] if spots else None


signal.signal(signal.SIGTERM, lambda *_: (stop_all(), sys.exit(1)))
try:
    os.makedirs(OUT, exist_ok=True)
    for f in glob.glob(os.path.join(MAPS, MAP + ".*")):
        os.remove(f)                                  # a map of an earlier run would pass step 3 on its own

    # ---------- 1. rooms, mapping, drifting odometry ----------
    step("simulation running", wait(lambda: seen["world"] and seen["odom"], 30))
    step("bridge connected to the fake Mega", wait(lambda: seen["connected"], 60))
    world_cmd(op="room", name="rooms")
    step("room 'rooms'", wait(lambda: seen["world"].get("name") == "rooms", 5))
    wait(lambda: False, 1.0)                          # R2 still at the start when slam takes its first scan
    start_slam_and_nav("mapping")
    step("slam mapping and map_nav up", wait(lambda: seen["mn"].get("slam") == "mapping" and seen["state"], 60))
    wait(lambda: False, 3.0)                          # slam_toolbox active and its first scan in
    press("mode:goto")                                # a mode button switches autonomous on in that mode
    step("autonomous mode on (Go to)", wait(lambda: seen["auto"] and seen["state"].get("mode") == "goto", 10))

    # ---------- 2. a tour in odom ----------
    t0 = time.time()
    for i, (gx, gy) in enumerate(TOUR):
        send_goal("odom", gx, gy)
        wait(lambda: state() not in ("arrived", "gave up"), 5)
        ok = wait(lambda: state() in ("arrived", "gave up"), 150) and state() == "arrived"
        step(f"tour goal {i + 1} ({gx}, {gy}) in odom reached", ok)
    o, t = seen["odom"], true_pose()
    drift = math.degrees(math.atan2(math.sin(o[2] - t[2]), math.cos(o[2] - t[2])))
    print(f"  tour took {time.time() - t0:.0f} s; odom {o[0]:.2f}, {o[1]:.2f} vs true {t[0]:.2f}, {t[1]:.2f}, "
          f"heading off by {drift:.1f} deg", flush=True)
    step("the odometry drifted (heading off by over 3 deg)", abs(drift) > 3.0)

    # ---------- 3. save ----------
    map_cmd.publish(String(data=json.dumps({"op": "save", "name": MAP})))
    base = os.path.join(MAPS, MAP)
    step("map saved: e2e.posegraph and e2e.data",
         wait(lambda: os.path.isfile(base + ".posegraph") and os.path.isfile(base + ".data"), 15))
    wait(lambda: "map saved" in (seen["mn"].get("why") or ""), 3)
    print(f"  map_nav: {seen['mn'].get('why')!r}", flush=True)
    step(f"start of the map saved: e2e.start.json {read_start(base)}", read_start(base) is not None)

    # ---------- 4. localize on it from the start ----------
    press("stick")                                    # autonomous off while nothing navigates
    wait(lambda: not seen["auto"], 3)
    stop("nav")
    stop("slam")
    world_cmd(op="reset")                             # R2 back at the start (the odometry starts again too)
    step("R2 back at its start", wait(lambda: true_pose() and math.hypot(true_pose()[0] + 3.0, true_pose()[1]) < 0.01,
                                      5))
    seen["mn"] = {}
    t0 = time.time()
    start_slam_and_nav("localize", MAP)
    wait(lambda: seen["mn"].get("slam") == "localize", 60)
    t1 = time.time()
    ok = wait(lambda: seen["mn"].get("loc") == "ok", LOC_OK_S)
    print(f"  map_nav up {t1 - t0:.0f} s after the launch; loc ok {time.time() - t1:.1f} s after that", flush=True)
    step(f"localized on the saved map (loc ok within 20 s + map_update_interval {MAP_UPDATE_S:g} s)", ok)

    # ---------- 5. a goal on the map ----------
    press("mode:goto")
    step("autonomous mode on again (Go to)", wait(lambda: seen["auto"] and seen["state"].get("mode") == "goto", 10))
    t0 = time.time()
    send_goal("map", *GOAL)
    wait(lambda: state() not in ("arrived", "gave up", "idle"), 10)
    ok = wait(lambda: state() in ("arrived", "gave up"), 180) and state() == "arrived"
    print(f"  took {time.time() - t0:.0f} s", flush=True)
    step(f"goal on the map {GOAL}: arrived", ok)
    wait(lambda: False, 1.5)                          # the feet ramp down
    t = true_pose()
    off = math.hypot(t[0] - GOAL[0], t[1] - GOAL[1])
    print(f"  true pose {t[0]:.2f}, {t[1]:.2f}: {off:.2f} m from the goal", flush=True)
    step("the true pose is within 0.35 m of it", off < 0.35)

    # ---------- 6. a route ----------
    map_cmd.publish(String(data=json.dumps({"op": "route", "points": [list(p) for p in ROUTE]})))
    step("route set on map_nav", wait(lambda: seen["mn"].get("route") == [list(p) for p in ROUTE], 5))
    step("route saved with the map: e2e.route.json", wait(lambda: load_route(MAP, MAPS) == ROUTE, 3))
    press("mode:patrol")
    visits, gave_up, t0 = [], 0, time.time()
    prev_state = None

    def route_progress():
        global gave_up, prev_state
        i = seen["mn"].get("route_i")
        if i is not None and (not visits or visits[-1] != i):
            visits.append(i)
        if state() == "gave up" and prev_state != "gave up":
            gave_up += 1
        prev_state = state()
        return visits[-4:] == [0, 1, 2, 0]

    ok = wait(route_progress, 360)
    print(f"  route_i went {visits} in {time.time() - t0:.0f} s, gave up {gave_up} times", flush=True)
    step("route: route_i goes 0, 1, 2, 0 (every point reached)", ok and visits[:4] == [0, 1, 2, 0] and gave_up == 0)

    # ---------- 7. kidnap ----------
    step("moving towards point 0 again", wait(lambda: seen["state"].get("v", 0) > 0.05, 10))
    spot = kidnap_spot(true_pose())
    step("a free spot 1.5 m away", spot is not None)
    world_cmd(op="place", x=spot[0], y=spot[1], th=true_pose()[2])
    t0 = time.time()
    seen_at = {}

    def kidnap_seen():
        if "stop" not in seen_at and state() in HARD_STOPS and seen["state"].get("v", 1) == 0:
            seen_at["stop"] = (time.time() - t0, state())
        if "lost" not in seen_at and seen["mn"].get("loc") == "lost":
            seen_at["lost"] = (time.time() - t0, seen["mn"].get("why"))
        return len(seen_at) == 2

    wait(kidnap_seen, 10.0)
    for k, what in (("stop", "navigator stopped"), ("lost", "map_nav loc lost")):
        print(f"  {what}: " + ("after %.1f s (%r)" % seen_at[k] if k in seen_at else "not in 10 s"), flush=True)
    step(f"kidnap to ({spot[0]:.2f}, {spot[1]:.2f}): the navigator stops (v 0, hard stop) within {KIDNAP_S:g} s",
         "stop" in seen_at and seen_at["stop"][0] <= KIDNAP_S)
    step(f"map_nav says loc lost within {KIDNAP_S:g} s", "lost" in seen_at and seen_at["lost"][0] <= KIDNAP_S)
    press("stick")
    wait(lambda: False, 1)
    print("ALL PASS", flush=True)
finally:
    stop_all()
