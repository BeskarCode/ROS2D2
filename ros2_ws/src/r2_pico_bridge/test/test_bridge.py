# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The bridge node against a FakePico on a pty (no hardware): rclpy in the test process."""

import base64
import json
import math
import os
import pty
import time
import tty

import pytest
import rclpy
from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
from sensor_msgs.msg import Imu, Range
from std_msgs.msg import Bool, String

import r2_sensors.config
from r2_pico_bridge.fake_pico import FakePico
from r2_pico_bridge.pico_bridge_node import PicoBridge

PACKAGE_YAML = os.path.join(os.path.dirname(__file__), "..", "..", "r2_sensors", "test", "sensors_tests.yaml")
NAMES = ["tof_front_left", "tof_front", "tof_front_right", "tof_floor",
         "sonar_front_left", "sonar_front_right", "sonar_rear", "sonar_left", "sonar_right"]


class Bench:
    """A FakePico behind a symlink (the node's port), the node, and a listener node."""

    def __init__(self, tmp_path, monkeypatch, proto=2):
        monkeypatch.setattr(r2_sensors.config, "USER_CONFIG", str(tmp_path / "none.yaml"))
        self.tmp = tmp_path
        self.config = tmp_path / "sensors.yaml"
        self.config.write_text(open(PACKAGE_YAML, encoding="utf-8").read(), encoding="utf-8")
        self.board = tmp_path / "pico_board.yaml"
        self.board.write_text("brightness: 2\n", encoding="utf-8")
        self.proto = proto
        self.port = tmp_path / "r2-pico"
        self.pico = None
        self.plug()
        self.node = PicoBridge(parameter_overrides=[
            rclpy.parameter.Parameter("port", value=str(self.port)),
            rclpy.parameter.Parameter("config", value=str(self.config)),
            rclpy.parameter.Parameter("reconnect_sec", value=0.2),
            rclpy.parameter.Parameter("stale_sec", value=1.0),
            rclpy.parameter.Parameter("telemetry_timeout_sec", value=1.0),
            rclpy.parameter.Parameter("mirror_timeout_sec", value=1.0),
            rclpy.parameter.Parameter("board_config", value=str(self.board)),
        ])
        self.ear = rclpy.create_node("ear")
        self.state = None
        self.connected = None
        self.ranges = {}
        self.ear.create_subscription(String, "/pico/state", self._on_state, 10)
        self.ask_tm = self.ear.create_publisher(Bool, "/pico/telemetry_request", 10)
        self.cmd = self.ear.create_publisher(String, "/pico/command", 10)
        self.ask_mir = self.ear.create_publisher(Bool, "/pico/mirror_request", 10)
        self.imu_data = self.ear.create_publisher(Imu, "/imu/data", 10)
        self.imu_status = self.ear.create_publisher(String, "/imu/status", 10)
        self.mirror = []
        self.ear.create_subscription(String, "/pico/mirror", lambda m: self.mirror.append(json.loads(m.data)), 10)
        self.ear.create_subscription(
            Bool, "/pico/connected", lambda m: setattr(self, "connected", m.data),
            QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        for n in NAMES:
            self.ear.create_subscription(Range, f"/range/{n}", lambda m, n=n: self.ranges.setdefault(n, []).append(m),
                                         qos_profile_sensor_data)

    def _on_state(self, m):
        self.state = json.loads(m.data)

    def plug(self):
        master, slave = pty.openpty()
        tty.setraw(slave)
        if self.port.is_symlink():
            self.port.unlink()
        self.port.symlink_to(os.ttyname(slave))
        self.slave = slave
        self.pico = FakePico(master, hb_period=0.2, proto=self.proto)

    def unplug(self):
        self.pico.close()
        os.close(self.slave)

    def spin_until(self, cond, secs=5.0):
        end = time.monotonic() + secs
        while time.monotonic() < end:
            rclpy.spin_once(self.node, timeout_sec=0.02)
            rclpy.spin_once(self.ear, timeout_sec=0.02)
            if cond():
                return True
        return False

    def close(self):
        self.node.destroy_node()
        self.ear.destroy_node()
        self.unplug()


@pytest.fixture
def bench(tmp_path, monkeypatch):
    rclpy.init()
    b = Bench(tmp_path, monkeypatch)
    yield b
    b.close()
    rclpy.shutdown()


def sensors(b):
    return (b.state or {}).get("sensors", {})


def test_on_connect_it_says_hello_and_sends_the_sensors(bench):
    assert bench.spin_until(lambda: bench.pico.cfg_lines)
    assert bench.pico.cfg_lines[0] == "CFG V:2 V:3 V:4 V:5 S:10:11 S:12:13 S:14:15 S:18:19 S:20:21"
    assert bench.spin_until(lambda: bench.connected is True)
    assert bench.spin_until(lambda: sensors(bench) == {n: "not_responding" for n in NAMES})
    assert bench.state["connected"] is True and bench.state["firmware"] == "0.2.0"
    assert bench.state["config_error"] is None
    bench.spin_until(lambda: False, 0.5)
    assert bench.ranges == {}


def test_a_sensor_that_answers_publishes_its_range(bench):
    bench.pico.states = "ONNNNNN"
    bench.pico.readings = {0: 420}
    assert bench.spin_until(lambda: bench.ranges.get("tof_front_left"))
    m = bench.ranges["tof_front_left"][-1]
    assert m.range == pytest.approx(0.42)
    assert m.radiation_type == Range.INFRARED
    assert m.header.frame_id == "tof_front_left_link"
    assert m.max_range == pytest.approx(1.2)
    assert m.field_of_view == pytest.approx(math.radians(25))
    # the state goes out on the next heartbeat, which may come after the first reading
    assert bench.spin_until(lambda: sensors(bench).get("tof_front_left") == "ok")


def test_nothing_in_range_is_infinity(bench):
    bench.pico.states = "NNNNONN"
    bench.pico.readings = {4: -1}
    assert bench.spin_until(lambda: bench.ranges.get("sonar_front_left"))
    m = bench.ranges["sonar_front_left"][-1]
    assert math.isinf(m.range) and m.radiation_type == Range.ULTRASOUND


def test_a_sensor_that_stops_answering_stops_publishing(bench):
    bench.pico.states = "ONNNNNN"
    bench.pico.readings = {0: 420}
    assert bench.spin_until(lambda: bench.ranges.get("tof_front_left"))
    bench.pico.states = "NNNNNNN"
    assert bench.spin_until(lambda: sensors(bench).get("tof_front_left") == "not_responding")
    # let readings published before the 'N' arrive first, so they are not counted below
    bench.spin_until(lambda: False, 0.3)
    # an R that was already on its way must not be published once the sensor is 'N'
    bench.node.on_line("R 0:300")
    count = len(bench.ranges["tof_front_left"])
    bench.spin_until(lambda: False, 0.5)
    assert len(bench.ranges["tof_front_left"]) == count


def test_a_pico_without_sensors_gets_them_again(bench):
    assert bench.spin_until(lambda: bench.pico.cfg_lines)
    bench.pico.n = None             # as if it had restarted
    assert bench.spin_until(lambda: len(bench.pico.cfg_lines) >= 2)


def test_unplug_and_plug_again(bench):
    assert bench.spin_until(lambda: bench.connected is True)
    bench.unplug()
    assert bench.spin_until(lambda: bench.connected is False, 4)
    assert bench.spin_until(lambda: bench.state and bench.state["connected"] is False)
    bench.plug()
    assert bench.spin_until(lambda: bench.pico.cfg_lines, 4)
    assert bench.spin_until(lambda: bench.connected is True)


def test_saving_sensors_yaml_sends_the_new_sensors(bench):
    assert bench.spin_until(lambda: bench.pico.cfg_lines)
    text = bench.config.read_text(encoding="utf-8")
    start = text.index("sonar_rear:")
    bench.config.write_text(text[:start], encoding="utf-8")
    t = os.path.getmtime(bench.config) + 5
    os.utime(bench.config, (t, t))
    assert bench.spin_until(lambda: bench.pico.cfg_lines[-1] == "CFG V:2 V:3 V:4 V:5 S:10:11 S:12:13", 4)
    assert bench.spin_until(lambda: "sonar_rear" not in sensors(bench))


def test_a_broken_sensors_yaml_keeps_the_last_good_one(bench):
    assert bench.spin_until(lambda: sensors(bench) == {n: "not_responding" for n in NAMES})
    sent = len(bench.pico.cfg_lines)
    bench.config.write_text("tof_front: [1", encoding="utf-8")
    t = os.path.getmtime(bench.config) + 5
    os.utime(bench.config, (t, t))
    bench.spin_until(lambda: False, 1.5)
    assert len(bench.pico.cfg_lines) == sent
    assert sensors(bench) == {n: "not_responding" for n in NAMES}


def test_a_refused_cfg_is_shown(bench):
    bench.unplug()
    bench.plug()
    bench.pico.cfg_error = "pin 16 reserved"     # before the node reconnects (reconnect_sec 0.2)
    assert bench.spin_until(lambda: bench.state and bench.state.get("config_error") == "pin 16 reserved", 4)


def test_a_glitched_negative_reading_is_never_infinity(bench):
    bench.pico.states = "ONNNNNN"
    assert bench.spin_until(lambda: sensors(bench).get("tof_front_left") == "ok")
    bench.node.on_line("R 0:-5")
    bench.spin_until(lambda: False, 0.3)
    assert not any(math.isinf(m.range) for m in bench.ranges.get("tof_front_left", []))


def test_closer_than_range_min_is_range_min(bench):
    bench.pico.states = "ONNNNNN"
    bench.pico.readings = {0: 10}          # something touching the ToF: 1 cm, under its 3 cm minimum
    assert bench.spin_until(lambda: bench.ranges.get("tof_front_left"))
    assert bench.ranges["tof_front_left"][-1].range == pytest.approx(0.03)


def test_no_pico_sensors_is_still_connected(bench):
    lidar_only = "lidar:\n  type: rplidar_c1\n  port: /dev/r2-lidar\n  x: 0.17\n  y: 0\n  z: 0.11\n"
    bench.config.write_text(lidar_only, encoding="utf-8")
    t = os.path.getmtime(bench.config) + 5
    os.utime(bench.config, (t, t))
    assert bench.spin_until(lambda: bench.pico.cfg_lines and bench.pico.cfg_lines[-1] == "CFG", 4)
    bench.spin_until(lambda: False, 2.0)        # longer than stale_sec
    assert bench.connected is True and bench.state["connected"] is True


def test_state_has_commit_and_proto(bench):
    assert bench.spin_until(lambda: bench.state and bench.state.get("commit") == "fake123")
    assert bench.state["firmware"] == "0.2.0" and bench.state["proto"] == 2


def test_telemetry_on_request_and_off_after_the_timeout(bench):
    assert bench.spin_until(lambda: bench.connected is True)
    assert bench.state.get("telemetry") is None
    assert "TM 1" not in bench.pico.lines                    # nothing until asked

    def asking():
        bench.ask_tm.publish(Bool(data=True))
        return bench.state and bench.state.get("telemetry")
    assert bench.spin_until(asking)
    assert bench.pico.lines.count("TM 1") == 1               # asked once, not on every request
    assert bench.state["telemetry"]["rps"] == [20, 20]
    # the console goes away: no more requests -> off within the timeout (1 s here)
    assert bench.spin_until(lambda: "TM 0" in bench.pico.lines, 3)
    assert bench.spin_until(lambda: bench.state.get("telemetry") is None, 3)


def test_telemetry_false_turns_it_off_at_once(bench):
    assert bench.spin_until(lambda: bench.connected is True)
    assert bench.spin_until(lambda: (bench.ask_tm.publish(Bool(data=True)), "TM 1" in bench.pico.lines)[1])
    bench.ask_tm.publish(Bool(data=False))
    assert bench.spin_until(lambda: "TM 0" in bench.pico.lines, 0.5)


def test_telemetry_resent_after_reconnect(bench):
    assert bench.spin_until(lambda: bench.connected is True)
    assert bench.spin_until(lambda: (bench.ask_tm.publish(Bool(data=True)), "TM 1" in bench.pico.lines)[1])
    bench.unplug()
    assert bench.spin_until(lambda: (bench.ask_tm.publish(Bool(data=True)), bench.connected is False)[1], 4)
    bench.plug()
    assert bench.spin_until(lambda: (bench.ask_tm.publish(Bool(data=True)), "TM 1" in bench.pico.lines)[1], 4)


def touch_later(path):
    t = os.path.getmtime(path) + 5
    os.utime(path, (t, t))


def test_ui_sent_after_cfg_and_on_file_change(bench):
    assert bench.spin_until(lambda: "UI t=30 b=2 led=auto" in bench.pico.lines)
    lines = bench.pico.lines
    assert lines.index("UI t=30 b=2 led=auto") > max(i for i, l in enumerate(lines) if l.startswith("CFG"))
    bench.board.write_text("display_timeout_s: 0\nleds: errors\n", encoding="utf-8")
    touch_later(bench.board)
    assert bench.spin_until(lambda: "UI t=0 b=2 led=err" in bench.pico.lines, 4)
    assert bench.spin_until(lambda: bench.state.get("settings_supported") is True)


def test_a_broken_board_file_keeps_the_last_good_settings(bench):
    assert bench.spin_until(lambda: "UI t=30 b=2 led=auto" in bench.pico.lines)
    n = len([l for l in bench.pico.lines if l.startswith("UI")])
    bench.board.write_text("brightness: 9\n", encoding="utf-8")
    touch_later(bench.board)
    bench.spin_until(lambda: False, 2.5)
    assert len([l for l in bench.pico.lines if l.startswith("UI")]) == n


def test_ui_resent_after_reconnect(bench):
    assert bench.spin_until(lambda: "UI t=30 b=2 led=auto" in bench.pico.lines)
    bench.unplug()
    assert bench.spin_until(lambda: bench.connected is False, 4)
    bench.plug()
    assert bench.spin_until(lambda: "UI t=30 b=2 led=auto" in bench.pico.lines, 4)


def test_command_only_disp_and_id(bench):
    assert bench.spin_until(lambda: bench.connected is True)
    for c in ("ID US3", "DISP on VL2", "BOOT", "TM 1", "DISP on\nBOOT"):
        bench.cmd.publish(String(data=c))
    assert bench.spin_until(lambda: "DISP on VL2" in bench.pico.lines)
    bench.spin_until(lambda: False, 0.3)
    assert "ID US3" in bench.pico.lines
    assert "BOOT" not in bench.pico.lines and "TM 1" not in bench.pico.lines


def test_old_firmware_marks_settings_unsupported(tmp_path, monkeypatch):
    rclpy.init()
    old = Bench.__new__(Bench)
    try:
        Bench.__init__(old, tmp_path, monkeypatch, proto=1)
        assert old.spin_until(lambda: old.state and old.state.get("settings_supported") is False)
        n = len([l for l in old.pico.lines if l.startswith("UI")])
        old.spin_until(lambda: False, 1.5)
        assert len([l for l in old.pico.lines if l.startswith("UI")]) == n     # not hammered
    finally:
        old.close()
        rclpy.shutdown()


def release(bench, on):
    from std_srvs.srv import SetBool
    client = bench.ear.create_client(SetBool, "/pico/release")
    assert client.wait_for_service(timeout_sec=2.0)
    fut = client.call_async(SetBool.Request(data=on))
    assert bench.spin_until(lambda: fut.done())
    return fut.result()


def test_release_sends_boot_and_keeps_port_closed(bench):
    assert bench.spin_until(lambda: bench.connected is True)
    assert release(bench, True).success
    assert bench.spin_until(lambda: "BOOT" in bench.pico.lines)
    assert bench.spin_until(lambda: bench.connected is False, 4)
    hellos = bench.pico.lines.count("HELLO")
    bench.spin_until(lambda: False, 1.5)                    # reconnect_sec is 0.2: it would have
    assert bench.pico.lines.count("HELLO") == hellos        # opened it again by now


def test_release_false_reconnects_and_resends_everything(bench):
    assert bench.spin_until(lambda: bench.connected is True)
    assert release(bench, True).success
    assert bench.spin_until(lambda: bench.connected is False, 4)
    bench.unplug()                      # the Pico restarts with the new firmware...
    bench.plug()                        # ...and comes back as a new serial device
    assert release(bench, False).success
    assert bench.spin_until(lambda: bench.pico.cfg_lines and "UI t=30 b=2 led=auto" in bench.pico.lines, 4)
    assert bench.spin_until(lambda: bench.connected is True)


def test_state_says_what_the_display_shows(bench):
    assert bench.spin_until(lambda: bench.state and bench.state.get("display") == "off")
    bench.cmd.publish(String(data="DISP on US2"))
    assert bench.spin_until(lambda: bench.state.get("display") == "US2")


# --- the board mirror (MIR, proto 3) ---------------------------------------------

@pytest.fixture
def bench3(tmp_path, monkeypatch):
    rclpy.init()
    b = Bench(tmp_path, monkeypatch, proto=3)
    yield b
    b.close()
    rclpy.shutdown()


def asking_mirror(b):
    b.ask_mir.publish(Bool(data=True))


def test_mirror_request_sends_mir_and_renews_it(bench3):
    assert bench3.spin_until(lambda: bench3.connected is True)
    assert "MIR 1" not in bench3.pico.lines                  # nothing until asked
    assert bench3.spin_until(lambda: (asking_mirror(bench3), "MIR 1" in bench3.pico.lines)[1])
    assert bench3.spin_until(lambda: (asking_mirror(bench3), bench3.pico.lines.count("MIR 1") >= 2)[1], 4)


def test_two_requesters_do_not_double_mir(bench3):
    assert bench3.spin_until(lambda: bench3.connected is True)
    assert bench3.spin_until(lambda: (asking_mirror(bench3), "MIR 1" in bench3.pico.lines)[1])
    for _ in range(5):
        asking_mirror(bench3)
        bench3.spin_until(lambda: False, 0.1)
    assert bench3.pico.lines.count("MIR 1") == 1             # renewed every 2 s, not per request


def test_mirror_stops_after_the_timeout_and_on_false(bench3):
    assert bench3.spin_until(lambda: bench3.connected is True)
    assert bench3.spin_until(lambda: (asking_mirror(bench3), "MIR 1" in bench3.pico.lines)[1])
    assert bench3.spin_until(lambda: "MIR 0" in bench3.pico.lines, 3)   # nobody asks any more
    assert bench3.spin_until(lambda: (asking_mirror(bench3), bench3.pico.lines.count("MIR 1") == 2)[1], 3)
    bench3.ask_mir.publish(Bool(data=False))
    assert bench3.spin_until(lambda: bench3.pico.lines.count("MIR 0") == 2, 1)


def test_mirror_publishes_leds_and_picture(bench3):
    assert bench3.spin_until(lambda: bench3.connected is True)
    def got():
        asking_mirror(bench3)
        return any(m.get("leds") and m.get("fb") for m in bench3.mirror)
    assert bench3.spin_until(got)
    m = [m for m in bench3.mirror if m.get("leds") and m.get("fb")][-1]
    assert m["leds"] == "100010000"
    assert base64.b64decode(m["fb"]) == FakePico.PICTURE
    assert m["display_on"] is True and m["supported"] is True


def test_mirror_button_press_goes_out_once(bench3):
    assert bench3.spin_until(lambda: bench3.connected is True)
    assert bench3.spin_until(lambda: (asking_mirror(bench3), bench3.pico.mir)[1])
    bench3.pico.press_button("short")
    assert bench3.spin_until(lambda: any(m.get("btn") == "short" for m in bench3.mirror))
    i = next(i for i, m in enumerate(bench3.mirror) if m.get("btn") == "short")
    assert bench3.spin_until(lambda: len(bench3.mirror) > i + 1)
    assert bench3.mirror[i + 1]["btn"] is None


def test_press_from_the_console_reaches_the_pico(bench3):
    assert bench3.spin_until(lambda: bench3.connected is True)
    assert bench3.spin_until(lambda: (bench3.cmd.publish(String(data="PRESS long")), "PRESS long" in bench3.pico.lines)[1])


def test_old_pico_has_no_mirror(bench):
    assert bench.spin_until(lambda: bench.connected is True)
    assert bench.spin_until(lambda: (asking_mirror(bench), bench.state.get("mirror_supported") is False)[1])
    assert "MIR 1" not in bench.pico.lines                   # proto 2: never asked


def test_mirror_cleared_when_the_pico_goes(bench3):
    assert bench3.spin_until(lambda: bench3.connected is True)
    assert bench3.spin_until(lambda: (asking_mirror(bench3), any(m.get("fb") for m in bench3.mirror))[1])
    bench3.unplug()
    assert bench3.spin_until(lambda: bench3.mirror[-1] == {"leds": None, "fb": None, "display_on": False,
                                                          "btn": None, "supported": None}, 4)
    bench3.plug()                                            # the fixture unplugs it at the end


def test_a_renamed_sensor_keeps_measuring_under_its_new_name(bench):
    # The web console renames a sensor when it is turned (its name follows where it points); its
    # pins stay, so the CFG line to the Pico is the same. The new name must still take over: state,
    # /range/<new name>, and nothing under the old one.
    bench.pico.states = "ONNNNNN"
    bench.pico.readings = {0: 420}
    assert bench.spin_until(lambda: sensors(bench).get("tof_front_left") == "ok")
    got = []
    bench.ear.create_subscription(Range, "/range/tof_left", lambda m: got.append(m), qos_profile_sensor_data)
    text = bench.config.read_text(encoding="utf-8")
    assert "tof_front_left:" in text
    bench.config.write_text(text.replace("tof_front_left:", "tof_left:"), encoding="utf-8")
    touch_later(bench.config)
    assert bench.spin_until(lambda: "tof_left" in sensors(bench) and "tof_front_left" not in sensors(bench))
    assert bench.spin_until(lambda: len(got) > 0)
    assert bench.spin_until(lambda: sensors(bench).get("tof_left") == "ok")


def test_an_error_on_one_line_does_not_kill_the_reader(bench, monkeypatch):
    # BRG-3: an exception while handling a line used to end the reader thread for good
    # (/pico/connected stayed down until the node was restarted)
    bench.pico.states = "ONNNNNN"
    bench.pico.readings = {0: 420}
    assert bench.spin_until(lambda: sensors(bench).get("tof_front_left") == "ok")
    real = bench.node.on_readings
    calls = {"n": 0}

    def flaky(items):
        calls["n"] += 1
        if calls["n"] == 1:
            raise KeyError("boom")
        real(items)
    monkeypatch.setattr(bench.node, "on_readings", flaky)
    bench.ranges.clear()
    assert bench.spin_until(lambda: calls["n"] >= 2 and bench.ranges.get("tof_front_left"))
    assert bench.node._reader.is_alive()


def test_noise_without_newlines_is_thrown_away(bench):
    # BRG-6: 8 kB with no newline is noise: the buffer does not grow for ever, and lines after it count
    bench.pico.states = "ONNNNNN"
    bench.pico.readings = {0: 420}
    assert bench.spin_until(lambda: sensors(bench).get("tof_front_left") == "ok")
    os.write(bench.pico.fd, b"x" * 9000)
    bench.ranges.clear()
    assert bench.spin_until(lambda: len(bench.ranges.get("tof_front_left", [])) >= 3)
    assert bench.node._reader.is_alive()


def test_readings_arrive_one_by_one_not_in_pairs(bench):
    # BRG-1: read(256) with a 0.1 s timeout handed the 50 ms readings over two at a time
    bench.pico.states = "ONNNNNN"
    bench.pico.readings = {0: 420}
    assert bench.spin_until(lambda: sensors(bench).get("tof_front_left") == "ok")
    got = []
    bench.ear.create_subscription(Range, "/range/tof_front_left", lambda m: got.append(m.header.stamp.sec + m.header.stamp.nanosec * 1e-9),
                                  qos_profile_sensor_data)
    assert bench.spin_until(lambda: len(got) >= 12, 5)
    gaps = [b - a for a, b in zip(got[1:], got[2:])]
    # stamped as they are read: in pairs, half the gaps are ~0 and half ~100 ms; one by one they are all around 50 ms
    assert sum(1 for g in gaps if g < 0.015) <= len(gaps) // 4, gaps


def test_a_failed_write_waits_before_opening_again(bench):
    # REV-5: a write that fails (a stuck port, write_timeout) drops the port; the reader must still
    # wait reconnect_sec (0.2 s here) before opening it again, as after a failed read
    assert bench.spin_until(lambda: bench.connected is True)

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
    assert bench.node._write("HELLO\n") is False
    assert bench.node.ser is None
    assert bench.spin_until(lambda: bench.node.ser is not None, 4)
    assert time.monotonic() - t0 >= 0.18


# --- the IMU page (fw 0.4.0): the bridge sends the IMU line only while the board shows it ---

def imu_lines(b):
    return [l for l in b.pico.lines if l.startswith("IMU ")]


def feed_imu(b, connected=True, levelled=True):
    b.imu_status.publish(String(data=json.dumps({"connected": connected, "levelled": levelled})))
    m = Imu()
    m.orientation.w = 1.0
    b.imu_data.publish(m)


def test_no_imu_line_while_the_display_shows_something_else(bench):
    assert bench.spin_until(lambda: bench.state and bench.state.get("display") == "off")
    bench.cmd.publish(String(data="DISP on all"))
    assert bench.spin_until(lambda: bench.state.get("display") == "all")
    end = time.monotonic() + 0.8
    bench.spin_until(lambda: feed_imu(bench) or time.monotonic() > end, 2.0)
    assert imu_lines(bench) == []


def test_imu_line_while_the_imu_page_shows(bench):
    assert bench.spin_until(lambda: bench.state and bench.state.get("display") == "off")
    bench.cmd.publish(String(data="DISP on IMU"))
    assert bench.spin_until(lambda: bench.state.get("display") == "IMU")
    assert bench.spin_until(lambda: feed_imu(bench) or any(l.endswith(" 3") for l in imu_lines(bench)))
    assert imu_lines(bench)[-1] == "IMU 0 0 0 0 0 3"


def test_imu_silent_for_a_second_sends_not_connected(bench):
    assert bench.spin_until(lambda: bench.state and bench.state.get("display") == "off")
    bench.cmd.publish(String(data="DISP on IMU"))
    assert bench.spin_until(lambda: bench.state.get("display") == "IMU")
    assert bench.spin_until(lambda: feed_imu(bench) or any(l.endswith(" 3") for l in imu_lines(bench)))
    n = len(imu_lines(bench))
    assert bench.spin_until(lambda: any(int(l.split()[6]) & 1 == 0 for l in imu_lines(bench)[n:]), 3.0)
