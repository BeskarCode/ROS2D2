# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""run_recorder with ROS (on the Pi): a forward run of 5 s gives a bag and its summary. Its own
recorder, in its own domain, into a temporary folder: the ROS2D2 service is not touched."""
import glob
import json
import os
import signal
import subprocess
import time

import pytest

rclpy = pytest.importorskip("rclpy")
from rclpy.qos import DurabilityPolicy, QoSProfile  # noqa: E402
from std_msgs.msg import String  # noqa: E402


def test_a_forward_run_gives_a_bag_and_its_summary(tmp_path):
    from ament_index_python.packages import get_package_share_directory
    import yaml
    with open(os.path.join(get_package_share_directory("r2_nav"), "config", "recorder.yaml"), encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    cfg["root"] = str(tmp_path / "runs")
    (tmp_path / "rec.yaml").write_text(yaml.safe_dump(cfg))
    env = dict(os.environ, ROS_DOMAIN_ID=os.environ.get("ROS_DOMAIN_ID", "77"))
    rec = subprocess.Popen(["ros2", "run", "r2_nav", "run_recorder", "--ros-args", "-p", f"config:={tmp_path / 'rec.yaml'}"],
                           env=env, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT,
                           start_new_session=True)     # `ros2 run` does not pass a SIGINT on: the group gets it
    rclpy.init()
    node = rclpy.create_node("run_recorder_test")
    latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
    mode = node.create_publisher(String, "/r2/mode", latched)
    reason = node.create_publisher(String, "/r2/auto_mode/reason", latched)
    nav = node.create_publisher(String, "/nav/state", 10)

    def spin(s):
        end = time.time() + s
        while time.time() < end:
            rclpy.spin_once(node, timeout_sec=0.05)
    try:
        spin(3.0)                                    # the recorder up
        mode.publish(String(data="forward"))
        for _ in range(50):                          # 5 s of a forward run
            nav.publish(String(data=json.dumps({"state": "forward", "why": "clear ahead"})))
            spin(0.1)
        mode.publish(String(data=""))
        reason.publish(String(data="stick"))
        deadline = time.time() + 30
        summaries = []
        while time.time() < deadline and not summaries:
            spin(0.5)
            summaries = glob.glob(str(tmp_path / "runs" / "*_forward" / "summary.json"))
        assert summaries, "no summary.json in 30 s"
        run = os.path.dirname(summaries[0])
        assert glob.glob(os.path.join(run, "bag", "*.mcap"))
        assert not os.path.exists(os.path.join(run, "recording"))
        with open(summaries[0], encoding="utf-8") as f:
            s = json.load(f)
        assert s["header"]["mode"] == "forward" and s["header"]["end_reason"] == "stick"
        assert "recorder_error" not in s["header"]
        assert any(e["kind"] == "nav" for e in s["events"])
    finally:
        node.destroy_node()
        rclpy.shutdown()
        os.killpg(rec.pid, signal.SIGINT)
        rec.wait(15)
