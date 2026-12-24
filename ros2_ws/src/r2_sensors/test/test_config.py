# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import math
import os
import re

import pytest
import yaml

from r2_sensors.config import (PICO_RESERVED, SensorConfigError, angle_bounds, lidar_name, load_sensors,
                               parse_sensors, transforms)


def VL(name, extra):
    """One valid VL53L0X at x 0.2, y 0.07, z 0.25, plus extra lines."""
    lines = f"{name}:\n  type: vl53l0x\n  x: 0.2\n  y: 0.07\n  z: 0.25\n  pico: {{xshut: 2}}\n"
    return lines + "".join(f"  {line}\n" for line in extra.splitlines() if line)


LIDAR_200 = "lidar:\n  type: rplidar_c1\n  port: /dev/r2-lidar\n  x: 0.17\n  y: 0\n  z: 0.11\n"


def test_defaults_come_from_the_type():
    s = parse_sensors("tof_front:\n  type: vl53l0x\n  x: 0.2\n  y: 0\n  z: 0.25\n  pico: {xshut: 2}\n")
    assert s["tof_front"]["fov_deg"] == 25 and s["tof_front"]["range_max"] == 1.2
    assert s["tof_front"]["range_min"] == 0.03
    assert s["tof_front"]["yaw_deg"] == 0 and s["tof_front"]["pitch_deg"] == 0
    assert s["tof_front"]["stop_distance"] == 0


def test_order_is_kept():
    text = VL("b", "") + "a:\n  type: hcsr04\n  x: 0\n  y: 0\n  z: 0.3\n  pico: {trig: 3, echo: 4}\n"
    assert list(parse_sensors(text)) == ["b", "a"]


def test_no_sensors():
    assert parse_sensors("") == {}


@pytest.mark.parametrize("text,needle", [
    ("a: [1", "YAML"),
    ("x:\n  type: vl53l0x\n  x: 0\n  y: 0\n  z: 0\n  pico: {xshut: 2}\n"
     "x:\n  type: hcsr04\n  x: 0\n  y: 0\n  z: 0\n  pico: {trig: 3, echo: 4}\n", "x: duplicated"),
    ("Bad-Name:\n  type: vl53l0x\n  x: 0\n  y: 0\n  z: 0\n  pico: {xshut: 2}\n", "Bad-Name: name"),
    ("t:\n  type: laser\n  x: 0\n  y: 0\n  z: 0\n", "t: type"),
    ("t:\n  type: vl53l0x\n  y: 0\n  z: 0\n  pico: {xshut: 2}\n", "t: x"),
    ("t:\n  type: vl53l0x\n  x: 0\n  y: 0\n  z: 0\n  fov_deg: 0\n  pico: {xshut: 2}\n", "t: fov_deg"),
    ("t:\n  type: vl53l0x\n  x: 0\n  y: 0\n  z: 0\n  stop_distance: 2\n  pico: {xshut: 2}\n", "t: stop_distance"),
    ("t:\n  type: vl53l0x\n  x: 0\n  y: 0\n  z: 0\n", "t: pico"),
    ("t:\n  type: hcsr04\n  x: 0\n  y: 0\n  z: 0\n  pico: {trig: 3, echo: 3}\n", "t: pico"),
    ("a:\n  type: vl53l0x\n  x: 0\n  y: 0\n  z: 0\n  pico: {xshut: 2}\n"
     "b:\n  type: hcsr04\n  x: 0\n  y: 0\n  z: 0\n  pico: {trig: 2, echo: 4}\n", "b: pico pin 2"),
    ("t:\n  type: vl53l0x\n  x: 0\n  y: 0\n  z: 0\n  pico: {xshut: 29}\n", "t: pico"),
    ("l1:\n  type: rplidar_c1\n  port: /dev/a\n  x: 0\n  y: 0\n  z: 0\n"
     "l2:\n  type: rplidar_c1\n  port: /dev/b\n  x: 0\n  y: 0\n  z: 0\n", "one lidar"),
    ("- a\n- b\n", "sensors"),
    ("t:\n  type: [vl53l0x]\n  x: 0\n  y: 0\n  z: 0\n", "t: type"),
    ("[a]: 1\n", "name"),
    ("t:\n  type: vl53l0x\n  ? [x]\n  : 1\n", "plain text"),
    ("l:\n  type: rplidar_c1\n  port: \"<img src=x onerror=alert(1)>\"\n  x: 0\n  y: 0\n  z: 0\n", "l: port"),
])

def test_bad_files_say_what_is_wrong(text, needle):
    with pytest.raises(SensorConfigError, match=re.escape(needle)):
        parse_sensors(text)


def test_reloader_survives_any_broken_file(tmp_path):
    from r2_sensors.config import Reloader
    p = tmp_path / "sensors.yaml"
    p.write_text("t:\n  type: [vl53l0x]\n  x: 0\n  y: 0\n  z: 0\n", encoding="utf-8")
    r = Reloader(lambda: str(p))
    assert r.poll() is None and r.error


def test_yaw_left_is_positive():
    (_, _, q), = transforms(parse_sensors(VL("a", "yaw_deg: 90")))
    assert q == pytest.approx((0, 0, 0.70711, 0.70711), abs=1e-4)


def test_pitch_down_is_positive():
    (_, _, q), = transforms(parse_sensors(VL("a", "pitch_deg: 90")))
    assert q == pytest.approx((0, 0.70711, 0, 0.70711), abs=1e-4)


def test_frame_and_position():
    (child, xyz, _), = transforms(parse_sensors(VL("tof_front", "")))
    assert child == "tof_front_link" and xyz == (0.2, 0.07, 0.25)


def test_lidar_bounds():
    s = parse_sensors(LIDAR_200)
    assert lidar_name(s) == "lidar"
    assert angle_bounds(s["lidar"]) == pytest.approx((-math.radians(100), math.radians(100)))


def test_no_lidar():
    assert lidar_name(parse_sensors(VL("a", ""))) is None


def test_package_default_is_valid():
    path = os.path.join(os.path.dirname(__file__), "..", "config", "sensors.yaml")
    assert len(load_sensors(path)) == 10


def test_package_default_is_the_placement_guide_proposal():
    """hardware/sensor_mounts/SENSOR_PLACEMENT_GUIDE.md: the lidar has the front; 4 VL53L0X and 5 HC-SR04,
    symmetric (whatever one side sees, the other side sees too)."""
    raw = yaml.safe_load(open(os.path.join(os.path.dirname(__file__), "..", "config", "sensors.yaml"), encoding="utf-8"))
    types = sorted(v["type"] for v in raw.values())
    assert types == ["hcsr04"] * 5 + ["rplidar_c1"] + ["vl53l0x"] * 4
    assert set(raw) == {"lidar", "tof_table", "tof_floor", "tof_left", "tof_right",
                        "sonar_front", "sonar_left", "sonar_right", "sonar_rear_left", "sonar_rear_right"}
    for name, s in raw.items():          # every sensor off the centre line has its mirror image
        if s.get("y", 0) and name != "lidar":
            twin = [t for t in raw.values() if t["type"] == s["type"] and t["y"] == -s["y"] and t["x"] == s["x"]
                    and t.get("yaw_deg", 0) == -s.get("yaw_deg", 0) and t.get("z") == s.get("z")]
            assert twin, name
    assert raw["tof_floor"]["pitch_deg"] == 40           # the floor sensor looks down
    assert raw["sonar_left"]["z"] == 0.60 and raw["tof_left"]["z"] == 0.20     # each side at two heights
    assert {raw["sonar_rear_left"]["yaw_deg"], raw["sonar_rear_right"]["yaw_deg"]} == {170, -170}   # crossing behind
    assert raw["lidar"]["fov_deg"] == 360 and raw["lidar"]["blind_sectors"] == [[-167, -7]]


@pytest.mark.parametrize("pin", [0, 1, 6, 7, 8, 9, 16, 17, 22, 23, 24, 25, 26, 27, 28])
def test_reserved_pico_pins_are_refused(pin):
    text = f"tof_x:\n  type: vl53l0x\n  x: 0.2\n  y: 0\n  z: 0.2\n  pico: {{xshut: {pin}}}\n"
    with pytest.raises(SensorConfigError, match=re.escape(f"GP{pin} is reserved (I2C or the board)")):
        parse_sensors(text)


def test_pins_outside_the_board_keep_their_message():
    text = "tof_x:\n  type: vl53l0x\n  x: 0.2\n  y: 0\n  z: 0.2\n  pico: {xshut: 29}\n"
    with pytest.raises(SensorConfigError, match="pico pins are GPIO 0 to 28"):
        parse_sensors(text)


def test_at_most_twelve_pico_sensors():
    block = "s{i}:\n  type: hcsr04\n  x: 0.2\n  y: 0\n  z: 0.2\n  pico: {{trig: {t}, echo: {e}}}\n"
    pins = [p for p in range(29) if p not in PICO_RESERVED]     # 14 left with the carrier's LEDs
    text = "".join(block.format(i=i, t=pins[2 * i], e=pins[2 * i + 1]) for i in range(2))
    text += "".join(f"v{i}:\n  type: vl53l0x\n  x: 0.2\n  y: 0\n  z: 0.2\n  pico: {{xshut: {pins[4 + i]}}}\n"
                    for i in range(10))
    assert len(parse_sensors(text)) == 12
    tofs = "".join(f"t{i}:\n  type: vl53l0x\n  x: 0.2\n  y: 0\n  z: 0.2\n  pico: {{xshut: {p}}}\n"
                   for i, p in enumerate(pins[:13]))
    with pytest.raises(SensorConfigError, match="at most 12 sensors on the Pico"):
        parse_sensors(tofs)


# --- the lidar's own settings ----------------------------------------------------------------------
from r2_sensors.config import scan_sectors  # noqa: E402


def test_lidar_defaults_are_todays():
    s = parse_sensors(LIDAR_200)["lidar"]
    assert (s["motor"], s["scan_mode"], s["inverted"], s["blind_sectors"]) == ("always", "Standard", False, [])


@pytest.mark.parametrize("extra,msg", [("motor: sometimes", "motor"), ("scan_mode: ''", "scan_mode"),
                                       ("inverted: 1", "inverted"), ("blind_sectors: [[170, 200]]", "blind_sectors"),
                                       ("blind_sectors: [[10, 10]]", "blind_sectors"),
                                       ("blind_sectors: [[-180, 180]]", "blind_sectors"),
                                       ("blind_sectors: [[0, 90], [90, 180], [180, -90], [-90, 0]]", "blind_sectors"),
                                       ("blind_sectors: [10, 20]", "blind_sectors")])
def test_lidar_bad_settings_rejected(extra, msg):
    with pytest.raises(SensorConfigError, match=msg):
        parse_sensors(LIDAR_200 + "  " + extra + "\n")


def test_lidar_good_settings():
    s = parse_sensors(LIDAR_200 + "  motor: with_modes\n  scan_mode: DenseBoost\n  inverted: true\n"
                      "  blind_sectors: [[100, 140], [170, -170]]\n")["lidar"]
    assert (s["motor"], s["scan_mode"], s["inverted"]) == ("with_modes", "DenseBoost", True)
    assert s["blind_sectors"] == [[100.0, 140.0], [170.0, -170.0]]


def test_sectors_mirror_when_inverted():
    s = parse_sensors(LIDAR_200 + "  blind_sectors: [[100, 140]]\n  inverted: true\n")["lidar"]
    assert scan_sectors(s) == pytest.approx([(math.radians(-140), math.radians(-100))])
    s = parse_sensors(LIDAR_200 + "  blind_sectors: [[100, 140]]\n")["lidar"]
    assert scan_sectors(s) == pytest.approx([(math.radians(100), math.radians(140))])


def test_lidar_motor_off_survives_yaml():
    # YAML 1.1 reads a bare off as false: still the motor setting "off"
    assert parse_sensors(LIDAR_200 + "  motor: off\n")["lidar"]["motor"] == "off"
    assert parse_sensors(LIDAR_200 + "  motor: 'off'\n")["lidar"]["motor"] == "off"


# --- a sensor can be ignored (in use / ignored switch in the console) ------------------------------
from r2_sensors.config import in_use  # noqa: E402


def test_enabled_defaults_true():
    assert parse_sensors(VL("tof_a", ""))["tof_a"]["enabled"] is True


def test_enabled_must_be_bool():
    with pytest.raises(SensorConfigError, match="enabled"):
        parse_sensors(VL("tof_a", "enabled: 1"))


def test_in_use_drops_ignored():
    s = parse_sensors(VL("tof_a", "enabled: false") + LIDAR_200)
    assert list(in_use(s)) == ["lidar"]


def test_colour_optional_and_kept():
    assert "colour" not in parse_sensors(VL("tof_a", ""))["tof_a"]
    assert parse_sensors(VL("tof_a", 'colour: "#ff8800"'))["tof_a"]["colour"] == "#ff8800"


@pytest.mark.parametrize("bad", ["colour: #ff8800", 'colour: "red"', 'colour: "#ff88"', "colour: 3"])
def test_colour_must_be_hex(bad):
    with pytest.raises(SensorConfigError, match="colour"):
        parse_sensors(VL("tof_a", bad))


def test_lidar_point_colours_default_and_kept():
    s = parse_sensors(LIDAR_200)["lidar"]
    assert s["points_colour"] == "#3fb950" and s["near_colour"] == "#f85149"
    s = parse_sensors(LIDAR_200 + '  points_colour: "#58a6ff"\n  near_colour: "#f97316"\n')["lidar"]
    assert s["points_colour"] == "#58a6ff" and s["near_colour"] == "#f97316"


@pytest.mark.parametrize("bad", ['points_colour: "green"', "near_colour: #ff0000", 'near_colour: "#ff00"'])
def test_lidar_point_colours_must_be_hex(bad):
    with pytest.raises(SensorConfigError, match="colour"):
        parse_sensors(LIDAR_200 + f"  {bad}\n")


# ---- each sensor's mode (free / floor), floor calibration and margins in cm

def test_mode_defaults_from_the_angle_and_margins_to_3_cm():
    s = parse_sensors(VL("tof_floor", "pitch_deg: 40"))["tof_floor"]
    assert s["mode"] == "floor" and s["step_cm"] == 3.0 and s["obstacle_cm"] == 3.0
    assert parse_sensors(VL("s", "pitch_deg: -10"))["s"]["mode"] == "free"
    assert parse_sensors(VL("s", "pitch_deg: 30"))["s"]["mode"] == "free"


def test_a_20_degree_sensor_can_be_a_floor_sensor():
    assert parse_sensors(VL("s", "pitch_deg: 20\nmode: floor"))["s"]["mode"] == "floor"


def test_a_floor_sensor_must_look_down_at_least_10_degrees():
    with pytest.raises(SensorConfigError, match="look down at least 10"):
        parse_sensors(VL("s", "pitch_deg: 5\nmode: floor"))


@pytest.mark.parametrize("key", ["step_cm", "obstacle_cm"])
@pytest.mark.parametrize("bad", [0, -1, 25, "x"])
def test_margins_are_more_than_0_and_at_most_20_cm(key, bad):
    with pytest.raises(SensorConfigError, match=key):
        parse_sensors(VL("s", f"pitch_deg: 40\n{key}: {bad}"))


def test_a_calibration_reads_back():
    s = parse_sensors(VL("s", "pitch_deg: 40\nfloor_normal: 0.41\nfloor_spread: 0.004\n"
                               "floor_at: {z: 0.25, pitch_deg: 40}"))["s"]
    assert s["floor_normal"] == 0.41 and s["floor_spread"] == 0.004
    assert s["floor_at"] == {"z": 0.25, "pitch_deg": 40.0}


@pytest.mark.parametrize("extra,key", [
    ("floor_normal: 0", "floor_normal"), ("floor_normal: x", "floor_normal"),
    ("floor_spread: -0.1", "floor_spread"), ("floor_at: 3", "floor_at"), ("floor_at: {z: 0.25}", "floor_at"),
])
def test_bad_calibration_values_are_refused(extra, key):
    with pytest.raises(SensorConfigError, match=key):
        parse_sensors(VL("s", f"pitch_deg: 40\n{extra}"))


def test_mode_must_be_free_or_floor():
    with pytest.raises(SensorConfigError, match="mode"):
        parse_sensors(VL("s", "mode: wall"))


def test_the_lidar_has_no_mode():
    assert "mode" not in parse_sensors(LIDAR_200)["lidar"]
