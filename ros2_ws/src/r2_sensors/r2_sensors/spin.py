# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Spin nodes with the cheapest executor this ROS has.

rclpy's default executor rebuilds its wait set in Python on every wake-up: with ~16
subscriptions, /odom at 20 Hz, /scan at 10 Hz and a 10 Hz timer that alone took ~20 % of a
Pi 4 core per node with R2 standing still. The EventsExecutor (rclpy.experimental, Jazzy and
later) does that bookkeeping in C++. Falls back to the default one where it is missing.

Here and not in r2_nav because r2_nav depends on r2_sensors, not the other way round; r2_nav.spin
re-exports it.
"""
import rclpy
from rclpy.executors import ExternalShutdownException


def make_executor():
    try:
        from rclpy.experimental import EventsExecutor
        return EventsExecutor()
    except ImportError:
        return rclpy.executors.SingleThreadedExecutor()


def spin(*nodes):
    """Spin one or several nodes in one executor (one thread) until shutdown."""
    ex = make_executor()
    for node in nodes:
        ex.add_node(node)
    try:
        ex.spin()
    finally:
        ex.shutdown()


def run(*node_classes, args=None):
    """The whole main() of a node executable: init, build the nodes, spin them together, clean up.
    Several classes put several nodes in one process (one interpreter, rclpy and numpy instead of one
    each, ~35 MB saved per node on the Pi). A node's on_exit(), if it has one, runs before it is
    destroyed."""
    rclpy.init(args=args)
    nodes = []
    try:
        for cls in node_classes:
            nodes.append(cls())            # one at a time: if one fails to start, the others still get cleaned up
        spin(*nodes)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        for node in nodes:
            on_exit = getattr(node, "on_exit", None)
            try:
                if on_exit is not None and rclpy.ok():
                    on_exit()              # its last words, while it can still publish
            finally:
                node.destroy_node()
        rclpy.try_shutdown()
