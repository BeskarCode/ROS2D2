# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""NAV-11 / NAV-15: run() puts several nodes in one process; each says its last words (on_exit) and is
destroyed, also when another one failed to start or the spin stopped."""
import pytest

rclpy = pytest.importorskip("rclpy")
from rclpy.node import Node  # noqa: E402

from r2_sensors.spin import run  # noqa: E402

LOG = []


class A(Node):
    def __init__(self):
        super().__init__("spin_test_a")
        self.create_timer(0.05, self._stop)

    def _stop(self):
        raise KeyboardInterrupt     # what Ctrl+C does to a spinning executor

    def on_exit(self):
        LOG.append(("a exit", rclpy.ok()))

    def destroy_node(self):
        LOG.append("a destroyed")
        return super().destroy_node()


class B(Node):
    def __init__(self):
        super().__init__("spin_test_b")

    def on_exit(self):
        LOG.append(("b exit", rclpy.ok()))

    def destroy_node(self):
        LOG.append("b destroyed")
        return super().destroy_node()


class Broken(Node):
    def __init__(self):
        raise RuntimeError("cannot start")


def test_two_nodes_one_process_both_say_goodbye():
    LOG.clear()
    run(A, B, args=[])
    assert LOG == [("a exit", True), "a destroyed", ("b exit", True), "b destroyed"]
    assert not rclpy.ok()


def test_one_that_cannot_start_does_not_leave_the_others_behind():
    LOG.clear()
    with pytest.raises(RuntimeError):
        run(B, Broken, args=[])
    assert LOG == [("b exit", True), "b destroyed"]
    assert not rclpy.ok()

