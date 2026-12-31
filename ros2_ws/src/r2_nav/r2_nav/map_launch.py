# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The map's nodes for the launch files, and changing them with ROS2D2 running: slam_toolbox, map_nav,
locate, explore and (nav2 tier) Nav2. The launch itself stops the old ones, waits until they are gone and
starts the new ones; the Mega, the lidar, the IMU, the navigator and the console stay as they are. No
process of its own. Meanwhile map_nav is silent, so the navigator takes R2 as not localized.
"""
import asyncio
import os
import time

from ament_index_python.packages import PackageNotFoundError, get_package_share_directory
from launch import Event, EventHandler
from launch.actions import EmitEvent, ExecuteLocal, LogInfo, OpaqueFunction, RegisterEventHandler
from launch.event_handlers import OnShutdown
from launch.events import matches_action
from launch.events.process import ShutdownProcess
from launch.logging import get_logger
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import LifecycleNode, Node
from launch_ros.event_handlers import OnStateTransition
from launch_ros.events.lifecycle import ChangeState
from lifecycle_msgs.msg import Transition

from r2_nav import map_choice
from r2_nav.slam_plan import map_base, slam_plan
from r2_sensors.hardware import capabilities, detect_profile

LOOK_S = 1.0         # s between looks at the choice


def _has(package):
    try:
        get_package_share_directory(package)
        return True
    except PackageNotFoundError:
        return False


def slam_actions(mode, name, use_sim_time=False):
    """slam_toolbox, building a map or localizing on the saved map `name`; nothing with off."""
    has_pkg = _has("slam_toolbox")
    if mode != "off" and not has_pkg:
        return [LogInfo(msg="slam_toolbox is not installed: no map (setup_r2_brain.sh installs it)")]
    base = map_base(name) if mode == "localize" else ""
    config_dir = os.path.join(get_package_share_directory("r2_nav"), "config")
    actions = []
    for node in slam_plan(mode, base, has_pkg, capabilities(detect_profile()), use_sim_time, config_dir):
        # slam_toolbox is a lifecycle node: a plain Node stays unconfigured and publishes nothing.
        # We configure and activate it here (as the package's own launch does), with no Nav2
        # lifecycle manager (use_lifecycle_manager: false), which the Pi 4 does not have.
        slam = LifecycleNode(package=node["package"], executable=node["executable"],
                             name="slam_toolbox", namespace="", output="screen", parameters=node["params"])
        configure = EmitEvent(event=ChangeState(lifecycle_node_matcher=matches_action(slam),
                                                transition_id=Transition.TRANSITION_CONFIGURE))
        activate = RegisterEventHandler(OnStateTransition(
            target_lifecycle_node=slam, start_state="configuring", goal_state="inactive",
            handle_once=True,        # else the next slam_toolbox, of the same name, would be activated twice
            entities=[LogInfo(msg="slam_toolbox activating"),
                      EmitEvent(event=ChangeState(lifecycle_node_matcher=matches_action(slam),
                                                  transition_id=Transition.TRANSITION_ACTIVATE))]))
        actions += [slam, configure, activate]
    return actions


def map_nodes(slam, name, config):
    """map_nav, explore and (on a saved map) locate; nothing with off. config: nav.yaml."""
    if slam == "off":
        return []

    def node(executable, **params):
        return Node(package="r2_nav", executable=executable, name=executable, output="screen",
                    respawn=True, respawn_delay=2.0, parameters=[params])
    return [
        # the map planner (A* on slam_toolbox's map, the route of Patrol) in a process of its own: a long
        # plan never holds up the navigator's tick. It gives goals, never velocities. since: a route sent
        # before this map was chosen belongs to the old one (a latched topic hands it over again)
        node("map_nav", config=config, slam=slam, map=name, since=time.time()),
        # Explore's head: it looks at the map and gives the next goal
        node("explore", config=config, slam=slam),
        # where R2 is on a saved map: it looks, a person confirms. In a process of its own (a search takes seconds)
        *([node("locate", map=name)] if slam == "localize" else []),
    ]


class MapChosen(Event):
    """The old map's nodes are gone: start the ones of the choice."""

    name = "r2_nav.MapChosen"


def map_switch(actions, path=map_choice.PATH, look_s=LOOK_S):
    """What a launch file adds to run the map chosen (slam:= and map:= at start, then map_choice's file).
    actions(slam, name): what runs for a choice, as a list of actions."""
    log = get_logger("map")
    now = {"choice": None, "running": [], "task": None}

    def start(_context):
        c = now["choice"]
        log.info(f"map: {c['slam']} {c['map']}".rstrip())
        try:
            out = actions(c["slam"], c["map"])
        except Exception as e:                   # noqa: BLE001 - no map, never no ROS2D2
            log.error(f"map: not started: {e}")
            out = []
        now["running"] = [a for a in out if isinstance(a, ExecuteLocal)]
        return out

    async def watch(context):
        while True:
            await asyncio.sleep(look_s)
            choice = map_choice.read(path)
            if choice is None or choice == now["choice"] or now["running"] is None:
                continue
            old = now["running"]
            for a in old:                    # this also ends its respawn; the launch kills what does not stop
                await context.emit_event(ShutdownProcess(process_matcher=matches_action(a)))
            if old:                          # two slam_toolbox at once would fight over map -> odom
                await asyncio.wait([a.get_asyncio_future() for a in old])
            now["choice"], now["running"] = map_choice.read(path) or choice, None    # None: until start runs
            await context.emit_event(MapChosen())

    def begin(context):
        slam, name = (LaunchConfiguration(k).perform(context) for k in ("slam", "map"))
        now["choice"] = map_choice.at_start(slam, name, path)
        now["task"] = context.asyncio_loop.create_task(watch(context))
        return start(context)

    def end(_event, _context):
        if now["task"] is not None:
            now["task"].cancel()

    return [RegisterEventHandler(EventHandler(matcher=lambda e: isinstance(e, MapChosen), entities=[OpaqueFunction(function=start)])),
            RegisterEventHandler(OnShutdown(on_shutdown=end)),
            OpaqueFunction(function=begin)]
