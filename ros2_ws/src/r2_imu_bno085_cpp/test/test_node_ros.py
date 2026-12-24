# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The IMU node seen from outside, on a Pi with ROS (rclpy): topics, rates, /tf_static, services,
parameters saved to the settings file, a port that is not there, Ctrl-C. The same test passes with
the Python node, the referee:

    python3 -m pytest -q test/test_node_ros.py                         # the C++ node
    IMU_PKG=r2_imu_bno085 python3 -m pytest -q test/test_node_ros.py   # the Python one"""
import json
import os
import signal
import subprocess
import time

import pytest

rclpy = pytest.importorskip("rclpy")
from rcl_interfaces.msg import Parameter, ParameterType, ParameterValue  # noqa: E402
from rcl_interfaces.srv import SetParameters  # noqa: E402
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy  # noqa: E402
from sensor_msgs.msg import Imu  # noqa: E402
from std_msgs.msg import Float32, String  # noqa: E402
from std_srvs.srv import Trigger  # noqa: E402
from tf2_msgs.msg import TFMessage  # noqa: E402

PKG = os.environ.get("IMU_PKG", "r2_imu_bno085_cpp")
DOMAIN = "78"


def start(tmp_path, *params):
    env = dict(os.environ, ROS_DOMAIN_ID=DOMAIN, ROS_AUTOMATIC_DISCOVERY_RANGE="LOCALHOST")
    args = ["ros2", "run", PKG, "bno085_node", "--ros-args", "-p", f"user_file:={tmp_path / 'imu.yaml'}"]
    for p in params:
        args += ["-p", p]
    return subprocess.Popen(args, env=env, start_new_session=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def stop(proc):
    if proc.poll() is None:
        os.killpg(proc.pid, signal.SIGINT)
        try:
            proc.wait(5)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)


@pytest.fixture(scope="module")
def ros():
    os.environ["ROS_DOMAIN_ID"] = DOMAIN
    os.environ["ROS_AUTOMATIC_DISCOVERY_RANGE"] = "LOCALHOST"
    rclpy.init()
    node = rclpy.create_node("imu_test")
    yield node
    node.destroy_node()
    rclpy.shutdown()


def spin_for(node, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        rclpy.spin_once(node, timeout_sec=0.02)


def wait_for(node, cond, seconds=15.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end and not cond():
        rclpy.spin_once(node, timeout_sec=0.05)
    return cond()


@pytest.fixture
def sim(ros, tmp_path):
    proc = start(tmp_path, "simulate:=true")
    got = {"data": [], "tilt": [], "status": []}
    subs = [ros.create_subscription(Imu, "/imu/data", lambda m: got["data"].append(time.monotonic()), 50),
            ros.create_subscription(Float32, "/imu/tilt", lambda m: got["tilt"].append(m.data), 50),
            ros.create_subscription(String, "/imu/status", lambda m: got["status"].append(json.loads(m.data)), 50)]
    assert wait_for(ros, lambda: len(got["status"]) >= 2 and len(got["data"]) > 20), "the node did not start"
    yield proc, got, tmp_path
    for s in subs:
        ros.destroy_subscription(s)
    stop(proc)


def call(ros, srv_type, name, req, seconds=5.0):
    cli = ros.create_client(srv_type, name)
    assert cli.wait_for_service(timeout_sec=seconds), name
    fut = cli.call_async(req)
    assert wait_for(ros, fut.done, seconds), name
    ros.destroy_client(cli)
    return fut.result()


def set_param(ros, name, value):
    p = Parameter(name=name, value=ParameterValue(type=ParameterType.PARAMETER_STRING, string_value=value))
    if isinstance(value, bool):
        p.value = ParameterValue(type=ParameterType.PARAMETER_BOOL, bool_value=value)
    return call(ros, SetParameters, "/imu/set_parameters", SetParameters.Request(parameters=[p])).results[0]


def test_rates_and_status(ros, sim):
    _, got, _ = sim
    for k in got:
        got[k].clear()
    spin_for(ros, 3.0)
    assert 120 <= len(got["data"]) <= 180          # 50 a second
    assert 24 <= len(got["tilt"]) <= 36            # 10 a second
    assert 5 <= len(got["status"]) <= 7            # 2 a second
    st = got["status"][-1]
    assert st["simulate"] is True and st["connected"] is True and st["port"] == "simulated"
    assert list(st) == ["connected", "port", "fps", "bad_frames", "levelled", "level", "box", "front", "in_use",
                        "invert_yaw", "last_frame_age", "bump", "simulate", "error"]
    assert 90 <= st["fps"] <= 110


def test_tf_static_is_latched(ros, sim):
    tfs = []
    qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL, reliability=ReliabilityPolicy.RELIABLE)
    sub = ros.create_subscription(TFMessage, "/tf_static", lambda m: tfs.extend(m.transforms), qos)
    assert wait_for(ros, lambda: tfs, 5.0)
    t = tfs[0]
    assert (t.header.frame_id, t.child_frame_id) == ("base_link", "imu_link")
    assert abs(t.transform.translation.z - 0.30) < 1e-9 and t.transform.rotation.w == 1.0
    ros.destroy_subscription(sub)


def test_services(ros, sim):
    _, _, tmp = sim
    r = call(ros, Trigger, "/imu/level_here", Trigger.Request())
    # the pretend IMU is always moving: Level here refuses, as on a droid that is not still
    assert r.success is False and r.message.startswith("R2 moved ")
    r = call(ros, Trigger, "/imu/heading_zero", Trigger.Request())
    assert r.success is True and r.message == "Heading 0 is where R2 points now (until the node restarts)"
    r = call(ros, Trigger, "/imu/forget_calibration", Trigger.Request())
    assert r.success is True and r.message == "Calibration forgotten"
    assert "level: null" in (tmp / "imu.yaml").read_text()


def test_parameters_are_checked_applied_and_saved(ros, sim):
    _, got, tmp = sim
    r = set_param(ros, "box", "lying")
    assert r.successful
    assert "box: lying" in (tmp / "imu.yaml").read_text()
    r = set_param(ros, "front", "+z")
    assert not r.successful and r.reason == "front must be one of +x, -x, +y, -y"
    got["status"].clear()
    assert wait_for(ros, lambda: got["status"] and got["status"][-1]["box"] == "lying", 3.0)


def test_in_use_false_stops_the_data_not_the_status(ros, sim):
    _, got, tmp = sim
    assert set_param(ros, "in_use", False).successful
    spin_for(ros, 0.3)
    for k in got:
        got[k].clear()
    spin_for(ros, 1.5)
    assert got["data"] == [] and got["tilt"] == []
    assert len(got["status"]) >= 2 and got["status"][-1]["in_use"] is False
    assert "in_use: false" in (tmp / "imu.yaml").read_text()


def test_a_port_that_is_not_there(ros, tmp_path):
    # the settings file wins over the parameter (as the console sets it): the port goes there
    (tmp_path / "imu.yaml").write_text("port: /dev/no_such_port\n")
    proc = start(tmp_path, "reconnect_sec:=1.0")
    got = []
    sub = ros.create_subscription(String, "/imu/status", lambda m: got.append(json.loads(m.data)), 10)
    try:
        assert wait_for(ros, lambda: len(got) >= 4, 15.0)
        assert proc.poll() is None                      # still running
        assert all(s["connected"] is False for s in got[-3:])
        assert got[-1]["port"] == "/dev/no_such_port" and got[-1]["fps"] == 0
    finally:
        ros.destroy_subscription(sub)
        stop(proc)


def test_ctrl_c_stops_it_quickly(ros, tmp_path):
    proc = start(tmp_path, "simulate:=true")
    got = []
    sub = ros.create_subscription(String, "/imu/status", lambda m: got.append(m.data), 10)
    assert wait_for(ros, lambda: got, 15.0)
    ros.destroy_subscription(sub)
    t0 = time.monotonic()
    os.killpg(proc.pid, signal.SIGINT)
    proc.wait(5)
    assert time.monotonic() - t0 < 2.0
