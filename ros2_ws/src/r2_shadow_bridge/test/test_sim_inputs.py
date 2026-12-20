# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""2026-12-20: in the simulator R2 never moved (the speed loops waited for /odom_rf2o and /imu/data,
which the simulator does not publish). The simulation's bridge reads its speeds from the sim's /odom."""
import os

HERE = os.path.dirname(__file__)


def read(*p):
    with open(os.path.join(HERE, *p), encoding="utf-8") as f:
        return f.read()


def test_the_sim_bridge_reads_the_sims_odometry():
    launch = read("..", "..", "r2_sim", "launch", "sim.launch.py")
    assert '"odom_topic": "/odom"' in launch
    assert '"turn_rate_from_odom": True' in launch


def test_the_droid_keeps_the_lidar_and_the_imu():
    node = read("..", "r2_shadow_bridge", "mega_bridge_node.py")
    assert 'p("odom_topic", "/odom_rf2o")' in node
    assert 'p("turn_rate_from_odom", False)' in node
