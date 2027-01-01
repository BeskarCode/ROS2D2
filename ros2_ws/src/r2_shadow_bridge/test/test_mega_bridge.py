# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""REV-T7: the Mega bridge's serial reader against a pty (no Mega): one bad line does not kill it,
noise is thrown away, and a lost port is not opened again before reconnect_sec."""
import os
import pty
import threading
import time
import tty

import pytest
import rclpy

from r2_shadow_bridge.mega_bridge_node import MegaBridgeNode

MODES = os.path.join(os.path.dirname(__file__), "..", "..", "r2_nav", "config", "modes.yaml")


class Bench:
    def __init__(self, tmp_path):
        master, slave = pty.openpty()
        tty.setraw(slave)
        self.master, self.slave = master, slave
        self.port = tmp_path / "r2-mega"
        self.port.symlink_to(os.ttyname(slave))
        self.node = MegaBridgeNode(parameter_overrides=[
            rclpy.parameter.Parameter("port", value=str(self.port)),
            rclpy.parameter.Parameter("open_wait", value=0.0),
            rclpy.parameter.Parameter("reconnect_sec", value=0.5),
            rclpy.parameter.Parameter("modes_config", value=os.path.abspath(MODES)),
        ])
        self.rx = []
        self._stop = threading.Event()
        threading.Thread(target=self._drain, daemon=True).start()    # what the bridge sends: read and forget

    def _drain(self):
        while not self._stop.is_set():
            try:
                self.rx.append(os.read(self.master, 4096))
            except OSError:
                time.sleep(0.01)

    def send(self, data):
        os.write(self.master, data)

    def spin_until(self, cond, secs=5.0):
        end = time.monotonic() + secs
        while time.monotonic() < end:
            rclpy.spin_once(self.node, timeout_sec=0.02)
            if cond():
                return True
        return False

    def close(self):
        self._stop.set()
        self.node._stop.set()
        self.node.destroy_node()
        for fd in (self.master, self.slave):
            try:
                os.close(fd)
            except OSError:
                pass


@pytest.fixture
def bench(tmp_path):
    rclpy.init()
    b = Bench(tmp_path)
    yield b
    b.close()
    rclpy.shutdown()


def test_one_bad_line_does_not_kill_the_reader(bench, monkeypatch):
    assert bench.spin_until(lambda: bench.node.ser is not None)
    seen = []
    real = bench.node._on_line

    def flaky(line):
        seen.append(line)
        if line == "BOOM":
            raise KeyError("boom")
        real(line)
    monkeypatch.setattr(bench.node, "_on_line", flaky)
    bench.send(b"BOOM\nAUTO OFF stick\n")
    assert bench.spin_until(lambda: "AUTO OFF stick" in seen)
    assert bench.node._reader.is_alive()


def test_noise_is_thrown_away_and_the_next_line_counts(bench, monkeypatch):
    assert bench.spin_until(lambda: bench.node.ser is not None)
    seen = []
    monkeypatch.setattr(bench.node, "_on_line", seen.append)
    bench.send(b"x" * 9000)
    bench.spin_until(lambda: False, 0.5)          # read (and thrown away) before the next line comes
    bench.send(b"\nTRACK OFF\n")
    assert bench.spin_until(lambda: "TRACK OFF" in seen)
    assert not any(len(s) > 8192 for s in seen)


def test_a_failed_write_waits_before_opening_again(bench):
    # REV-5: opening the port resets the Mega, so a stuck port must not be reopened in a loop
    assert bench.spin_until(lambda: bench.node.ser is not None)

    class Broken:
        in_waiting = 0

        def write(self, data):
            raise OSError("stuck")

        def read(self, n):
            time.sleep(0.01)
            return b""

        def close(self):
            pass
    with bench.node.lock:
        bench.node.ser = Broken()
    t0 = time.monotonic()
    assert bench.node._write("ROS:AUTO:?\n") is False
    assert bench.node.ser is None
    assert bench.spin_until(lambda: bench.node.ser is not None, 4)
    assert time.monotonic() - t0 >= 0.45


def test_turn_rate_from_odom_feeds_the_turn_loop(bench):
    """2026-12-20: in the simulator R2 never moved: the speed loops wait for /odom_rf2o and /imu/data,
    which the simulator does not publish. With turn_rate_from_odom the odometry's own turn rate is the gyro."""
    from nav_msgs.msg import Odometry
    b = bench
    if True:
        b.node.set_parameters([rclpy.parameter.Parameter("turn_rate_from_odom", value=True)])
        o = Odometry()
        o.pose.pose.orientation.w = 1.0
        o.twist.twist.angular.z = 0.4
        b.node._on_odom(o)
        assert b.node.gyro == pytest.approx(0.4)
        assert b.node.gyro_t is not None
        assert b.node.speed_watch.poses            # and the pose still feeds the drive's loop


def _sent(bench):
    return b"".join(bench.rx).decode("ascii", "replace")


def test_nothing_is_sent_until_the_mega_says_it_booted(tmp_path):
    # 2026-12-24: the hello burst (76 bytes) overran the booting Mega's 64-byte buffer -> ERR unknown mode
    rclpy.init()
    b = Bench(tmp_path)
    try:
        assert b.spin_until(lambda: b.node.ser is not None)
        b.spin_until(lambda: False, 0.5)
        assert "ROS:BIND" not in _sent(b) and "ROS:AUTO:?" not in _sent(b)
        b.send(b"Entering Loop.AUTO OFF boot\r\nTRACK OFF boot\r\n")
        assert b.spin_until(lambda: "ROS:PAD:?" in _sent(b))       # the hello's last line
        out = _sent(b)
        assert "ROS:AUTO:?" in out and "ROS:BIND:CLEAR" in out and "ROS:BIND:FOOT_PS_L2," in out
    finally:
        b.close()
        rclpy.shutdown()


def test_the_hello_goes_anyway_when_the_mega_prints_no_boot_line(tmp_path):
    rclpy.init()
    b = Bench(tmp_path)
    b.node.boot_gate.timeout_s = 0.6
    try:
        assert b.spin_until(lambda: b.node.ser is not None)
        assert b.spin_until(lambda: "ROS:BIND:CLEAR" in _sent(b), 3.0)
    finally:
        b.close()
        rclpy.shutdown()


def test_the_drive_calibration_is_taken_when_it_changes_never_in_a_mode(bench, tmp_path, monkeypatch):
    import r2_shadow_bridge.mega_bridge_node as m
    f, n = tmp_path / "drive.yaml", bench.node
    monkeypatch.setattr(m, "DRIVE_FILE", str(f))
    n._load_drive()
    assert (n.param("drive_units_per_mps"), n.loop.start, n.turn_loop.start, n.turn_loop.gentle_from) == (50.0, 0.0, 14.0, 24.0)
    f.write_text("drive_units_per_mps: 88\nauto_start: 10\nauto_turn_start: 12\nauto_creep_units: 0\n")
    n.auto_on = True
    n._load_drive()
    assert n.param("drive_units_per_mps") == 50.0
    n.auto_on = False
    n._load_drive()
    assert (n.param("drive_units_per_mps"), n.loop.start, n.turn_loop.start, n.turn_loop.gentle_from) == (88.0, 10.0, 12.0, 24.0)
    assert n.param("auto_creep_units") == 0.0
    f.unlink()                                           # undone: the usual values again
    n._load_drive()
    assert (n.param("drive_units_per_mps"), n.loop.start, n.turn_loop.start, n.param("auto_creep_units")) == (50.0, 0.0, 14.0, 8.0)


def test_no_automatic_mode_until_it_is_calibrated(bench, monkeypatch):
    import r2_shadow_bridge.mega_bridge_node as m
    assert bench.spin_until(lambda: bench.node.ser is not None)
    said, sent = [], lambda: b"".join(bench.rx)
    monkeypatch.setattr(bench.node, "_publish_loop_warning", said.append)
    monkeypatch.setattr(m, "read_calibrated", lambda: None)
    bench.node._set_auto(True, "forward")
    assert bench.spin_until(lambda: b"ROS:AUTO:0" in sent()) and "not calibrated" in said[-1]
    bench.node._set_auto(False, "pi")
    monkeypatch.setattr(m, "read_calibrated", lambda: {"name": "Home", "at": 0})
    said.clear()
    bench.node._set_auto(True, "forward")
    assert not said and bench.node._start_problem() == ""


def test_it_finds_out_which_firmware_the_mega_runs(bench):
    import json
    from std_msgs.msg import String
    b = bench
    sent = lambda: b"".join(b.rx).decode("ascii", "replace")
    pad = lambda side, **v: b.node._on_pad(side, String(data=json.dumps({"id": "me", "buttons": 0x800, **v})))
    assert b.spin_until(lambda: b.node.ser is not None)
    b.send(b"AUTO OFF boot\nPAD F:none D:none\n")
    assert b.spin_until(lambda: b.node.pads["firmware"] == "shadow")
    b.rx.clear()
    pad("X", x=128, y=128, rx=128, ry=1)                 # a page that has not noticed: a Shadow never gets it
    b.spin_until(lambda: False, 0.3)
    assert "ROS:PAD:X" not in sent()
    b.send(b"PAD X:none\n")
    assert b.spin_until(lambda: b.node.pads["firmware"] == "padawan360")
    pad("X", x=128, y=128, rx=128, ry=1)
    assert b.spin_until(lambda: "ROS:PAD:X,00800,128,128,128," in sent())
    ry = int(sent().split("ROS:PAD:X,00800,128,128,128,")[1].split("\n")[0])
    assert 1 < ry < 128                                  # the stick limit holds here too
    b.rx.clear()
    pad("F", x=128, y=1)
    b.spin_until(lambda: False, 0.3)
    assert "ROS:PAD:F" not in sent()
