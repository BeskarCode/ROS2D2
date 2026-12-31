# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Nav2's nodes for the launch files (nav2.launch.py says what they are)."""
import os

from ament_index_python.packages import get_package_share_directory
from launch.actions import LogInfo
from launch_ros.actions import Node

from r2_nav.nav2_plan import EXECUTABLES, REMAPPED_NODES, nav2_plan, twist_stamped
from r2_nav.profile import nav2_installed


def nav2_actions(caps, use_sim_time=False):
    """Nav2's nodes on the profiles that have it; a line in the log on the others."""
    if not caps.get("nav2"):
        return [LogInfo(msg="Nav2: not on this hardware profile (light tier)")]
    distro = os.environ.get("ROS_DISTRO", "jazzy")
    plan = nav2_plan(caps, nav2_installed(), distro)
    if plan is None:
        return [LogInfo(msg="Nav2 is not installed: light tier (setup_r2_brain.sh installs it)")]
    params_file = os.path.join(get_package_share_directory("r2_nav"), "config", "nav2_params.yaml")
    remaps = list(plan["remaps"].items())
    # twist_stamped(distro): the same call nav.launch.py makes for the navigator, which reads /nav2/cmd_vel
    actions = [LogInfo(msg=f"Nav2 tier: {'TwistStamped' if twist_stamped(distro) else 'Twist'} on /nav2/cmd_vel")]
    for name in plan["nodes"]:
        package, executable = EXECUTABLES[name]
        # the distro's Twist type after the YAML (which carries Jazzy's false), so it wins
        params = [params_file, {"use_sim_time": use_sim_time}, plan["params"].get(name, {})]
        actions.append(Node(package=package, executable=executable, name=name, output="screen",
                            parameters=params,
                            # controller and behaviours publish a relative cmd_vel: to the raw topic, which
                            # collision_monitor reads (its own topics are parameters, no remap)
                            remappings=remaps if name in REMAPPED_NODES else []))
    return actions
