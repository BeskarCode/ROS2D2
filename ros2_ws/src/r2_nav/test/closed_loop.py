# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The whole loop without ROS, for tests and debugging: the simulated room and sensors (r2_sim),
the navigator (nav_core), the nodes' own inputs and ramps (shaping), and the bridge's unit conversion and limits.
Deterministic with a seed. drive(...) returns the trace:
(t, state, tries, x, y, heading deg, why, bump, v, w) per step; bump = it drove into something,
v and w = what reached the feet."""
import math

from r2_nav.follow_core import Follower
from r2_nav.modes import parse_modes
from r2_nav.nav_core import Navigator, parse_nav
from r2_nav.shaping import SensorInputs, shape
from r2_sim.world import SensorSim, World, blocked_move, sensor_pose, step_pose
from r2_shadow_bridge.protocol import twist_to_units, units_to_twist

DRIVE, TURN, MAX_LIN, MAX_ANG = 50.0, 30.0, 0.4, 0.6     # the bridge's defaults


def lidar_points(sim, world, pose, lidar):
    a0, inc, ranges = sim.scan(world, pose, lidar, 1.0)
    half = math.radians(lidar["fov_deg"] / 2)
    pts = []
    for i, r in enumerate(ranges):
        a = a0 + i * inc
        if math.isfinite(r) and abs(a) <= half + 1e-9:
            yaw = math.radians(lidar["yaw_deg"])
            pts.append((lidar["x"] + r * math.cos(a + yaw), lidar["y"] + r * math.sin(a + yaw)))
    return pts


def sensor_world(world, invisible):
    """What the sensors see: a copy of world without the obstacles in `invisible` (ids), which R2
    still bumps into (glass, a thin chair leg...). Same pose as world."""
    seen = World.from_json(world.to_json())
    for i in invisible:
        seen.apply({"op": "remove", "id": i})
    seen.pose = list(world.pose)
    return seen


def drive(world, sensors, goal, cfg=None, seconds=120.0, seed=1, dt=0.1, odom="real", invisible=(),
          nav_setup=None):
    """goal: (x, y) for Go to a point, or None for Go forward (along R2's heading).
    odom: "real" gives the navigator the true pose; "commands" the pose integrated from what reached
    the feet, bumps ignored (the droid without rf2o). invisible: obstacle ids the sensors miss but R2
    bumps into. nav_setup(nav): called once after the Navigator is made. world.pose stays the truth."""
    cfg = cfg or parse_nav("")
    nav = Navigator(cfg, sensors)
    if nav_setup is not None:
        nav_setup(nav)
    seen = sensor_world(world, invisible) if invisible else world
    odom_pose = tuple(world.pose)
    if goal is None:
        nav.start_forward(world.pose[2])
    else:
        nav.set_goal(*goal)
    sim = SensorSim(seed)
    inputs = SensorInputs()
    v_out = w_out = 0.0
    trace = []
    lidar = next(s for s in sensors.values() if s["type"] == "rplidar_c1")
    t = 0.0
    while t < seconds:
        pose = tuple(world.pose)
        seen.pose = list(pose)
        for n, s in sensors.items():
            if s["type"] != "rplidar_c1":
                inputs.on_range(n, t, sim.range_of(seen, pose, s), cfg["filter"])
        snap = inputs.snapshot(t)
        nav_pose = odom_pose if odom == "commands" else pose
        d = nav.step(t, nav_pose, lidar_points(sim, seen, pose, lidar), snap.ranges, True, speed=v_out,
                     lost=snap.lost)
        v_out, w_out = shape((v_out, w_out), d.v, d.w, d.hard_stop, cfg, dt)
        drive_u, turn_u = twist_to_units(v_out, w_out, DRIVE, TURN, MAX_LIN, MAX_ANG)
        v, w = units_to_twist(drive_u, turn_u, DRIVE, TURN)
        odom_pose = step_pose(odom_pose, v, w, dt)           # what the feet were told, bumps or not
        nxt = step_pose(world.pose, v, w, dt)
        bump = blocked_move(world, nxt) and v != 0
        if bump:
            nxt = (world.pose[0], world.pose[1], nxt[2])
        world.pose = list(nxt)
        trace.append((round(t, 1), d.state, d.tries, round(world.pose[0], 2), round(world.pose[1], 2),
                      round(math.degrees(world.pose[2])), d.why, bump, v, w))
        if d.state in ("arrived", "gave up"):
            break
        t += dt
    return trace


def follow(world, sensors, person_at, seconds=40.0, seed=1, dt=0.1, cfg=None, fcfg=None):
    """Follow a colour round the simulated room. person_at(t) -> (x, y) of the obstacle wearing the
    shirt. Returns rows (t, state, x, y, distance to the person, bump, v)."""
    cfg = cfg or parse_nav("")
    fcfg = fcfg or parse_modes("")["follow"]
    fol = Follower(fcfg, cfg, sensors)
    sim = SensorSim(seed)
    lidar = next(s for s in sensors.values() if s["type"] == "rplidar_c1")
    person = next(o for o in world.obstacles if o.get("marker"))
    fol.start(0.0)
    inputs = SensorInputs()
    trace = []
    t = 0.0
    while t < seconds:
        person["x"], person["y"] = person_at(t)
        pose = tuple(world.pose)
        view = world.marker_view(pose)
        marker = None if view is None else dict(view, t=t)
        for n, s in sensors.items():                             # filtered, as the follow node takes them
            if s["type"] != "rplidar_c1":
                inputs.on_range(n, t, sim.range_of(world, pose, s), cfg["filter"])
        ranges = inputs.snapshot(t).ranges
        d = fol.step(t, marker, lidar_points(sim, world, pose, lidar), ranges, pose=pose)
        drive_u, turn_u = twist_to_units(d.v, d.w, DRIVE, TURN, MAX_LIN, MAX_ANG)
        v, w = units_to_twist(drive_u, turn_u, DRIVE, TURN)
        nxt = step_pose(world.pose, v, w, dt)
        bump = blocked_move(world, nxt) and v != 0
        if bump:
            nxt = (world.pose[0], world.pose[1], nxt[2])
        world.pose = list(nxt)
        trace.append((round(t, 1), d.state, world.pose[0], world.pose[1],
                      math.hypot(person["x"] - world.pose[0], person["y"] - world.pose[1]), bump, v))
        t += dt
    return trace


def wander_run(world, sensors, mode, seconds=180.0, seed=1, dt=0.1, cfg=None, use_open=True):
    """Patrol ("patrol") or Free roam ("free") round the simulated room: the head (wander_core) gives
    the course, the navigator drives it. No faces. Rows: (t, nav state, x, y, distance to the start,
    bump, v, head state, why). use_open: the head gets the navigator's open directions (item 9)."""
    import random

    from r2_dome_tracker.control import Gains
    from r2_nav.wander_core import Wander
    cfg = cfg or parse_nav("")
    nav = Navigator(cfg, sensors)
    nav.wandering = True
    head = Wander(cfg["wander"], Gains(), random.Random(seed), mode == "patrol")
    head.start(0.0, tuple(world.pose))
    x0, y0 = world.pose[0], world.pose[1]
    sim = SensorSim(seed)
    inputs = SensorInputs()
    v_out = w_out = 0.0
    nav_state, open_dirs = None, None
    rows = []
    lidar = next(s for s in sensors.values() if s["type"] == "rplidar_c1")
    t = 0.0
    while t < seconds:
        pose = tuple(world.pose)
        out = head.step(t, pose, nav_state, [], 0.0, open_dirs if use_open else None)
        nav.steer(out.heading, out.hold)
        for n, s in sensors.items():
            if s["type"] != "rplidar_c1":
                inputs.on_range(n, t, sim.range_of(world, pose, s), cfg["filter"])
        snap = inputs.snapshot(t)
        d = nav.step(t, pose, lidar_points(sim, world, pose, lidar), snap.ranges, True, speed=v_out, lost=snap.lost)
        nav_state, open_dirs = d.state, d.open
        v_out, w_out = shape((v_out, w_out), d.v, d.w, d.hard_stop, cfg, dt)
        drive_u, turn_u = twist_to_units(v_out, w_out, DRIVE, TURN, MAX_LIN, MAX_ANG)
        v, w = units_to_twist(drive_u, turn_u, DRIVE, TURN)
        nxt = step_pose(world.pose, v, w, dt)
        bump = blocked_move(world, nxt) and v != 0
        if bump:
            nxt = (world.pose[0], world.pose[1], nxt[2])
        world.pose = list(nxt)
        rows.append((round(t, 1), d.state, world.pose[0], world.pose[1],
                     math.hypot(world.pose[0] - x0, world.pose[1] - y0), bump, v, out.state, d.why))
        t += dt
    return rows


def come_run(world, sensors, person, seconds=20.0, seed=1, dt=0.1, hfov=60.0, ccfg=None, cfg=None, dome_deg=0.0):
    """Runs Come here in the simulated room with a person at person=(x, y) staring at R2 (a 0.4 m
    post for the lidar and sensors, a face for the dome camera, the dome starting at dome_deg) and
    returns rows (t, state, x, y, heading deg, distance and bearing deg (+ = right) to the person,
    bump, v, dome deg)."""
    from r2_dome_tracker.control import DomeEstimate
    from r2_nav.come_core import FACE_M, Comer
    cfg = cfg or parse_nav("")
    ccfg = ccfg or parse_modes("")["come"]
    world.apply({"op": "add", "kind": "post", "x": person[0], "y": person[1], "r": 0.2, "height": 1.7})
    com = Comer(ccfg, cfg, sensors, hfov)
    sim = SensorSim(seed)
    dome = DomeEstimate()
    dome.angle = dome_deg
    lidar = next(s for s in sensors.values() if s["type"] == "rplidar_c1")
    com.start(0.0)
    inputs = SensorInputs()
    rows = []
    t = 0.0
    while t < seconds:
        pose = tuple(world.pose)
        dx, dy = person[0] - pose[0], person[1] - pose[1]
        dist = math.hypot(dx, dy)
        bearing = -math.degrees(math.atan2(dy, dx) - pose[2])
        bearing = (bearing + 180.0) % 360.0 - 180.0
        rel = bearing - dome.angle
        faces = []
        if abs(rel) <= hfov / 2:
            size = FACE_M / (2 * dist * math.tan(math.radians(hfov / 2)))
            faces = [(t, bearing, size, True, 0.5 + rel / hfov, 0.4)]
        for n, s in sensors.items():                             # filtered, as the follow node takes them
            if s["type"] != "rplidar_c1":
                inputs.on_range(n, t, sim.range_of(world, pose, s), cfg["filter"])
        ranges = inputs.snapshot(t).ranges
        d = com.step(t, faces, dome.angle, lidar_points(sim, world, pose, lidar), ranges, pose=pose)
        drive_u, turn_u = twist_to_units(d.v, d.w, DRIVE, TURN, MAX_LIN, MAX_ANG)
        v, w = units_to_twist(drive_u, turn_u, DRIVE, TURN)
        dome.update(d.dome, True, dt)
        nxt = step_pose(world.pose, v, w, dt)
        bump = blocked_move(world, nxt) and v != 0
        if bump:
            nxt = (world.pose[0], world.pose[1], nxt[2])
        world.pose = list(nxt)
        rows.append((round(t, 1), d.state, world.pose[0], world.pose[1], math.degrees(world.pose[2]),
                     math.hypot(person[0] - world.pose[0], person[1] - world.pose[1]), bearing, bump, v, dome.angle))
        t += dt
    return rows
