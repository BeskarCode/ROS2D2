# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The main launch only brings the simulation (fake Mega, simulated room) with sim:=true, and
never runs the real Mega bridge at the same time. Needs ROS (runs on the Pi or in Docker)."""
import importlib.util

import pytest

launch = pytest.importorskip("launch")
ament = pytest.importorskip("ament_index_python.packages")


def entities(sim, mega="true", pico="true"):
    from launch import LaunchContext
    from launch.actions import IncludeLaunchDescription
    from launch_ros.actions import Node

    path = ament.get_package_share_directory("r2_bringup") + "/launch/dome_tracker.launch.py"
    spec = importlib.util.spec_from_file_location("bringup", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    ctx = LaunchContext()
    ctx.launch_configurations.update({"sim": sim, "mega": mega, "pico": pico, "lidar": "auto", "web": "false", "port": "/dev/null",
                                      "slam": "off", "map": ""})
    out = []
    for e in mod.generate_launch_description().entities:
        if getattr(e, "condition", None) is not None and not e.condition.evaluate(ctx):
            continue
        if isinstance(e, IncludeLaunchDescription):
            src = e.launch_description_source
            # .location is only filled in once the launch runs; before that, the substitutions
            parts = getattr(src, "_LaunchDescriptionSource__location", None) or [src.location]
            out.append(("include", "".join(p if isinstance(p, str) else p.perform(ctx) for p in parts)))
        elif isinstance(e, Node):
            out.append(("node", e.node_executable))
    return out


def test_launch_without_sim_has_no_fake_mega():
    ents = entities("false")
    assert not any(kind == "include" and str(loc).endswith("sim.launch.py") for kind, loc in ents)
    assert ("node", "mega_bridge") in ents


def test_launch_with_sim_has_no_real_bridge():
    ents = entities("true")
    assert any(kind == "include" and str(loc).endswith("sim.launch.py") for kind, loc in ents)
    assert ("node", "mega_bridge") not in ents


def test_the_pico_bridge_runs_on_the_real_droid_only():
    assert ("node", "pico_bridge") in entities("false")
    assert ("node", "pico_bridge") not in entities("true")      # the simulation has its own /range
    assert ("node", "pico_bridge") not in entities("false", pico="false")


def nodes(sim, mega="true", pico="true"):
    """The launch context and the bringup's own Nodes whose condition holds (entities() without the includes)."""
    from launch import LaunchContext
    from launch_ros.actions import Node

    path = ament.get_package_share_directory("r2_bringup") + "/launch/dome_tracker.launch.py"
    spec = importlib.util.spec_from_file_location("bringup", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    ctx = LaunchContext()
    ctx.launch_configurations.update({"sim": sim, "mega": mega, "pico": pico, "lidar": "auto", "web": "false", "port": "/dev/null"})
    found = [e for e in mod.generate_launch_description().entities
             if isinstance(e, Node) and (getattr(e, "condition", None) is None or e.condition.evaluate(ctx))]
    return ctx, found


def respawn_of(node, ctx):
    from launch.utilities.type_utils import perform_typed_substitution
    v = node._ExecuteLocal__respawn            # Jazzy: ExecuteLocal keeps it private
    return v if isinstance(v, bool) else perform_typed_substitution(ctx, v, bool)


def test_every_droid_node_respawns_but_the_mega_bridge():
    # The Mega keeps an automatic mode on when the Pi goes quiet (it only stops the feet after 300 ms):
    # a mega_bridge that came back by itself would drive again with no new order from the controller
    # (checked with the bringup launch and docker/fake_mega.py, 2026-12-13). It is left to the service.
    ctx, found = nodes("false")
    for n in found:
        if n.node_executable == "mega_bridge":
            assert respawn_of(n, ctx) is False
            continue
        assert respawn_of(n, ctx) is True, n.node_executable
        assert n._ExecuteLocal__respawn_delay == 2.0, n.node_executable
    assert {n.node_executable for n in found} >= {"color_marker", "dome_tracker", "mega_bridge", "pico_bridge", "bno085_node"}
