# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The navigator, follow and wander in one process (NAV-11): each one was a Python process of its own
(~40 MB of the Pi's RAM each, ~70 MB saved together). Nothing else changes: each node keeps its
name (the console sets /navigator and /wander parameters), its topics and its own logic; one
executor (one thread) runs them in turn, as the three executors did each in its own process.

    ros2 run r2_nav nav navigator follow wander

The separate executables (navigator, follow, wander) are still there for the tests and benches.
dead_reckoning stays apart: /odom's timing is not shared with anybody.
"""
import sys

from rclpy.utilities import remove_ros_args

NODE_NAMES = ("navigator", "follow", "wander")


def pick(argv):
    """The node names asked for on the command line (ROS arguments already removed), in the
    usual order; an unknown name or none at all is an error."""
    names = list(argv)
    bad = [n for n in names if n not in NODE_NAMES]
    if bad or not names:
        raise SystemExit(f"usage: nav {' '.join(NODE_NAMES)} (one or more); unknown: {' '.join(bad)}")
    return [n for n in NODE_NAMES if n in names]


def node_class(name):
    if name == "navigator":
        from r2_nav.navigator_node import NavigatorNode
        return NavigatorNode
    if name == "follow":
        from r2_nav.follow_node import FollowNode
        return FollowNode
    from r2_nav.wander_node import WanderNode
    return WanderNode


def main(args=None):
    from r2_nav.spin import run
    argv = remove_ros_args(args if args is not None else sys.argv)[1:]
    run(*[node_class(n) for n in pick(argv)], args=args)


if __name__ == "__main__":
    main()
