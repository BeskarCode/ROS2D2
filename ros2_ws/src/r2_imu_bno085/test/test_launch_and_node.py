# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The node imports rclpy (not on the PC): check its wiring as text, and that the droid starts it."""

import pathlib

SRC = pathlib.Path(__file__).resolve().parents[1]


def imu_node_block(t):
    """The Node(...) of the IMU in a launch file's text, found by its executable."""
    i = t.index('executable="bno085_node"')
    start = t.rindex("Node(", 0, i)
    depth = 0
    for j in range(start + 4, len(t)):
        depth += {"(": 1, ")": -1}.get(t[j], 0)
        if depth == 0:
            return t[start:j + 1]
    raise AssertionError("unclosed Node(")


def check_imu_impl(t):
    """imu_impl:=cpp (the default, less CPU on the Pi 4) or python picks the package; the same node and parameters."""
    assert 'DeclareLaunchArgument("imu_impl", default_value="cpp", choices=["python", "cpp"]' in t
    block = imu_node_block(t)
    assert "'r2_imu_bno085_cpp' if" in block and "else 'r2_imu_bno085'" in block and 'LaunchConfiguration("imu_impl")' in block
    assert 'name="imu"' in block
    return block


def test_bringup_starts_the_imu_always():
    t = (SRC.parent / "r2_bringup/launch/dome_tracker.launch.py").read_text(encoding="utf-8")
    block = check_imu_impl(t)
    assert "condition=" not in block and "respawn=True" in block
    assert '"simulate"' not in block        # the real board also with sim:=true, never a pretend IMU (4c4eef4)
    assert 'share("r2_imu_bno085", "config", "imu.yaml")' in block   # the Python package's settings, both nodes


def test_imu_launch_offers_both_nodes():
    t = (SRC / "launch/imu.launch.py").read_text(encoding="utf-8")
    block = check_imu_impl(t)
    assert '"r2_imu_bno085"), "config", "imu.yaml"' in t


def test_node_offers_the_services_and_status():
    t = (SRC / "r2_imu_bno085/bno085_node.py").read_text(encoding="utf-8")
    for name in ("/imu/level_here", "/imu/heading_zero", "/imu/forget_calibration", "/imu/status",
                 "add_on_set_parameters_callback", "check_setting", "save_user", "sim_sample"):
        assert name in t, name


def test_package_depends_on_std_srvs_and_yaml():
    t = (SRC / "package.xml").read_text(encoding="utf-8")
    assert "std_srvs" in t and "python3-yaml" in t


def test_node_publishes_its_place_on_tf_static():
    t = (SRC / "r2_imu_bno085/bno085_node.py").read_text(encoding="utf-8")
    assert '"/tf_static"' in t and "TRANSIENT_LOCAL" in t and '"base_link"' in t
    assert "rotation.w = 1.0" in t          # /imu/data is already in R2's axes: no rotation in the TF
    cfg = (SRC / "config/imu.yaml").read_text(encoding="utf-8")
    for axis in ("x:", "y:", "z:"):
        assert f"\n    {axis}" in cfg, axis
    deps = (SRC / "package.xml").read_text(encoding="utf-8")
    assert "tf2_msgs" in deps and "geometry_msgs" in deps


def test_reader_stops_with_the_context():
    """SIGINT shuts the context before destroy_node: the reader must stop then, not publish into it."""
    t = (SRC / "r2_imu_bno085/bno085_node.py").read_text(encoding="utf-8")
    assert "self.context.on_shutdown(self._stop.set)" in t
    assert "not self.context.ok()" in t


def test_services_send_sigint_to_the_launch_only():
    """KillMode=control-group sent SIGINT to every node too: two each, KeyboardInterrupt in the log."""
    setup = SRC.parents[2] / "setup"
    for name in ("r2d2.service", "r2d2-lidar.service"):
        t = (setup / name).read_text(encoding="utf-8")
        assert "KillSignal=SIGINT" in t and "KillMode=mixed" in t, name
