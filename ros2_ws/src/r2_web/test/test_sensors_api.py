# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
from r2_web.sensors_api import save_sensors, sensors_payload

GOOD = "tof_front:\n  type: vl53l0x\n  x: 0.2\n  y: 0\n  z: 0.25\n  pico: {xshut: 2}\n"
BAD = "tof_front:\n  type: vl53l0x\n  x: 0.2\n  y: 0\n  z: 0.25\n"


def files(tmp_path):
    default = tmp_path / "pkg.yaml"
    default.write_text(GOOD, encoding="utf-8")
    return str(default), str(tmp_path / "user" / "sensors.yaml")


def test_package_file_when_nothing_saved(tmp_path):
    default, user = files(tmp_path)
    p = sensors_payload(default, user, str(tmp_path / "no-lidar"))
    assert p["saved"] is False and p["file"] == default and p["yaml"] == GOOD
    assert list(p["sensors"]) == ["tof_front"] and p["error"] is None
    assert p["lidar_device"] is False


def test_saved_file_wins(tmp_path):
    default, user = files(tmp_path)
    assert save_sensors(GOOD.replace("0.2", "0.3"), user)[0] == 200
    p = sensors_payload(default, user, str(tmp_path / "no-lidar"))
    assert p["saved"] is True and p["sensors"]["tof_front"]["x"] == 0.3


def test_broken_saved_file_is_reported_not_raised(tmp_path):
    default, user = files(tmp_path)
    save_sensors(GOOD, user)
    with open(user, "w", encoding="utf-8") as f:
        f.write(BAD)
    p = sensors_payload(default, user, str(tmp_path / "no-lidar"))
    assert p["sensors"] == {} and "tof_front" in p["error"] and p["yaml"] == BAD


def test_lidar_device_present(tmp_path):
    default, user = files(tmp_path)
    dev = tmp_path / "r2-lidar"
    dev.write_text("")
    assert sensors_payload(default, user, str(dev))["lidar_device"] is True


def test_save_adds_final_newline(tmp_path):
    _, user = files(tmp_path)
    code, body = save_sensors(GOOD.rstrip("\n"), user)
    assert code == 200 and body == {"ok": True, "file": user, "yaml": GOOD}   # the console keeps the text it saved
    with open(user, encoding="utf-8") as f:
        assert f.read() == GOOD


def test_bad_save_keeps_the_old_file(tmp_path):
    _, user = files(tmp_path)
    save_sensors(GOOD, user)
    code, body = save_sensors(BAD, user)
    assert code == 400 and body["error"].startswith("not saved: tof_front: pico")
    with open(user, encoding="utf-8") as f:
        assert f.read() == GOOD


# ---------- in use / ignored switch ----------
from r2_web.sensors_api import set_enabled  # noqa: E402

TWO = ("# my comment\n"
       "tof_a:\n  type: vl53l0x\n  x: 0.2\n  y: 0\n  z: 0.25\n  pico: {xshut: 2}\n"
       "tof_b:\n  type: vl53l0x\n  x: 0.2\n  y: 0.1\n  z: 0.25\n  pico: {xshut: 3}\n")


def test_set_enabled_changes_only_that_line(tmp_path):
    user = tmp_path / "user" / "sensors.yaml"
    user.parent.mkdir()
    user.write_text(TWO, encoding="utf-8")
    code, body = set_enabled(str(tmp_path / "pkg.yaml"), str(user), "tof_b", False)
    assert code == 200, body
    after = user.read_text(encoding="utf-8")
    assert after == TWO.replace("tof_b:\n  type: vl53l0x\n", "tof_b:\n  type: vl53l0x\n  enabled: false\n")
    assert set_enabled(str(tmp_path / "pkg.yaml"), str(user), "tof_b", True)[0] == 200
    assert user.read_text(encoding="utf-8") == after.replace("  enabled: false\n", "  enabled: true\n")


def test_set_enabled_starts_from_the_package_file(tmp_path):
    pkg = tmp_path / "pkg.yaml"
    pkg.write_text(TWO, encoding="utf-8")
    user = tmp_path / "user" / "sensors.yaml"
    assert set_enabled(str(pkg), str(user), "tof_a", False)[0] == 200
    assert "tof_a:\n  type: vl53l0x\n  enabled: false\n" in user.read_text(encoding="utf-8")
    assert pkg.read_text(encoding="utf-8") == TWO


def test_set_enabled_unknown_sensor(tmp_path):
    pkg = tmp_path / "pkg.yaml"
    pkg.write_text(TWO, encoding="utf-8")
    code, body = set_enabled(str(pkg), str(tmp_path / "u.yaml"), "tof_x", False)
    assert code == 400 and "unknown" in body["error"]


def test_set_enabled_broken_file(tmp_path):
    user = tmp_path / "u.yaml"
    user.write_text("tof_a: [broken", encoding="utf-8")
    code, body = set_enabled(str(tmp_path / "pkg.yaml"), str(user), "tof_a", False)
    assert code == 400 and user.read_text(encoding="utf-8") == "tof_a: [broken"


def test_set_enabled_returns_the_new_text(tmp_path):
    user = tmp_path / "u.yaml"
    user.write_text(TWO, encoding="utf-8")
    code, body = set_enabled(str(tmp_path / "pkg.yaml"), str(user), "tof_a", False)
    assert code == 200 and body["yaml"] == user.read_text(encoding="utf-8")


def test_set_enabled_header_with_a_comment(tmp_path):
    user = tmp_path / "u.yaml"
    user.write_text(TWO.replace("tof_b:\n", "tof_b:  # the rear one \n"), encoding="utf-8")
    code, body = set_enabled(str(tmp_path / "pkg.yaml"), str(user), "tof_b", False)
    assert code == 200, body
    assert "tof_b:  # the rear one \n  type: vl53l0x\n  enabled: false\n" in user.read_text(encoding="utf-8")


def test_set_enabled_flow_block_is_a_clear_400(tmp_path):
    user = tmp_path / "u.yaml"
    user.write_text("tof_a: {type: vl53l0x, x: 0.2, y: 0, z: 0.25, pico: {xshut: 2}}\n", encoding="utf-8")
    code, body = set_enabled(str(tmp_path / "pkg.yaml"), str(user), "tof_a", False)
    assert code == 400 and "File tab" in body["error"]


# ---------- calibrate a floor sensor, check a free one ----------
import pytest  # noqa: E402

from r2_sensors.config import parse_sensors  # noqa: E402
from r2_web.sensors_api import calibration, free_check, set_fields  # noqa: E402

FLOOR40 = {"type": "vl53l0x", "z": 0.26, "pitch_deg": 40.0, "mode": "floor", "range_max": 1.2}     # computed: 0.404 m


def test_calibration_takes_the_median_and_spread():
    code, body = calibration([0.41] * 8 + [0.405] * 4 + [0.415] * 7 + [None, 0.9], FLOOR40, False)     # one wild reading
    assert code == 200 and body["floor_normal"] == 0.41 and body["count"] == 20
    assert body["floor_spread"] == pytest.approx(0.01)


def test_calibration_refuses_with_a_mode_on():
    code, body = calibration([0.41] * 20, FLOOR40, True)
    assert code == 409 and "switch the automatic mode off first" in body["error"]


@pytest.mark.parametrize("readings", [[], [None] * 60, [0.41] * 9 + [None] * 40])
def test_calibration_refuses_fewer_than_10_readings(readings):
    code, body = calibration(readings, FLOOR40, False)
    assert code == 422 and "readings" in body["error"]


def test_calibration_takes_a_tof_s_own_noise():
    import random
    from statistics import median
    rng = random.Random(1)                                         # 1.5 cm: the simulator's ToF noise
    readings = [0.41 + rng.gauss(0, 0.015) for _ in range(60)]
    code, body = calibration(readings, FLOOR40, False)
    assert code == 200 and abs(body["floor_normal"] - 0.41) < 0.005 and body["floor_normal"] == round(median(readings), 3)


def test_calibration_refuses_a_spread_over_5_cm():
    code, body = calibration([0.38, 0.41, 0.44] * 10, FLOOR40, False)
    assert code == 422 and "spread" in body["error"]


@pytest.mark.parametrize("d", [0.15, 0.70])
def test_calibration_refuses_a_floor_far_from_the_computed_one(d):
    code, body = calibration([d] * 20, FLOOR40, False)
    assert code == 422 and "0.40 m" in body["error"]                    # says what it should read


def test_set_fields_changes_only_that_sensors_lines(tmp_path):
    user = tmp_path / "u.yaml"
    text = TWO.replace("tof_b:\n", "tof_b:   # floor\n  pitch_deg: 40\n  floor_normal: 0.5   # old\n")
    user.write_text(text, encoding="utf-8")
    fields = {"floor_normal": 0.41, "floor_spread": 0.004, "floor_at": {"z": 0.25, "pitch_deg": 40.0}}
    code, body = set_fields(str(tmp_path / "pkg.yaml"), str(user), "tof_b", fields)
    assert code == 200, body
    after = user.read_text(encoding="utf-8")
    assert [ln for ln in text.splitlines() if "floor_normal" not in ln] == [ln for ln in after.splitlines() if "floor_" not in ln]
    s = parse_sensors(after)
    assert s["tof_b"]["floor_normal"] == 0.41 and s["tof_b"]["floor_at"] == {"z": 0.25, "pitch_deg": 40.0}
    assert "floor_normal" not in s["tof_a"] and after.count("floor_normal") == 1
    assert set_fields(str(tmp_path / "pkg.yaml"), str(user), "tof_b", {**fields, "floor_normal": 0.42})[0] == 200
    assert user.read_text(encoding="utf-8") == after.replace("0.41", "0.42")


def test_set_enabled_still_works(tmp_path):
    user = tmp_path / "u.yaml"
    user.write_text(TWO, encoding="utf-8")
    assert set_enabled(str(tmp_path / "pkg.yaml"), str(user), "tof_a", False)[0] == 200
    assert parse_sensors(user.read_text(encoding="utf-8"))["tof_a"]["enabled"] is False


FREE = {"type": "vl53l0x", "z": 0.2, "pitch_deg": -5.0, "mode": "free", "range_max": 1.2}


def test_free_check_sees_the_floor():
    assert free_check([0.8, 0.82, None, 0.81], FREE) == {"sees": True, "median": 0.81, "count": 4}


def test_free_check_clear():
    assert free_check([None] * 30, FREE) == {"sees": False, "median": None, "count": 30}
    assert free_check([None] * 20 + [0.3] * 3, FREE)["sees"] is False       # a stray reading
    assert free_check([1.18] * 20, FREE)["sees"] is False                   # the end of its range
    assert free_check([], FREE) == {"sees": False, "median": None, "count": 0}


# ---------- the two routes, without the server ----------
from r2_web.sensors_api import calibrate, check_free  # noqa: E402

FILE = (TWO + "tof_floor:\n  type: vl53l0x\n  x: 0.2\n  y: 0\n  z: 0.26\n  pitch_deg: 40\n  pico: {xshut: 4}\n"
        "lidar:\n  type: rplidar_c1\n  port: /dev/r2-lidar\n  x: 0.17\n  y: 0\n  z: 0.11\n")


def saved(tmp_path):
    user = tmp_path / "u.yaml"
    user.write_text(FILE, encoding="utf-8")
    return str(tmp_path / "pkg.yaml"), str(user), user


def test_calibrate_saves_the_reading_and_where_the_sensor_was(tmp_path):
    pkg, u, user = saved(tmp_path)
    code, body = calibrate(pkg, u, "tof_floor", lambda n: [0.42] * 30, lambda: False)
    assert code == 200 and body["floor_normal"] == 0.42 and body["yaml"] == user.read_text(encoding="utf-8")
    s = parse_sensors(body["yaml"])["tof_floor"]
    assert s["floor_at"] == {"z": 0.26, "pitch_deg": 40.0} and s["floor_spread"] == 0.0


def test_calibrate_refused_leaves_the_file_alone(tmp_path):
    pkg, u, user = saved(tmp_path)
    modes = iter([False, True])                                   # a mode started while it measured
    assert calibrate(pkg, u, "tof_floor", lambda n: [0.42] * 30, lambda: next(modes))[0] == 409
    assert calibrate(pkg, u, "tof_floor", lambda n: [None] * 30, lambda: False)[0] == 422
    for name in ("tof_a", "lidar", "tof_x"):                       # free, the lidar, unknown
        assert calibrate(pkg, u, name, lambda n: [0.42] * 30, lambda: False)[0] == 400
    assert user.read_text(encoding="utf-8") == FILE


def test_check_free(tmp_path):
    pkg, u, _ = saved(tmp_path)
    assert check_free(pkg, u, "tof_a", lambda n: [0.8] * 30) == (200, {"sees": True, "median": 0.8, "count": 30})
    assert check_free(pkg, u, "lidar", lambda n: [])[0] == 400 and check_free(pkg, u, "tof_x", lambda n: [])[0] == 400
