# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The drive calibration's recordings by floor, the driver's yes, Apply and Undo."""
import pytest
import yaml

from r2_nav.drive_store import BRIDGE, NAV, DriveCalibration, DriveError, read_calibrated, read_drive, set_values

NAV_TEXT = "# mine\nmax_speed: 0.35   # m/s\naccel: 0.25\nwander:\n  max_speed: 0.15\n"


class Rig:
    def __init__(self, tmp_path):
        self.t, self.text, self.heard = 0.0, NAV_TEXT, []
        self.c = DriveCalibration(lambda: (self.text, {"decel": 0.25, **yaml.safe_load(self.text)}), self.save,
                                  self.heard.append, str(tmp_path), lambda: self.t)

    def save(self, text):
        self.text = text
        return 200, {}

    def drive(self, units, v, seconds=6.0, push=(1.0, 5.0)):
        t0, x = self.t, 0.0
        while self.t < t0 + seconds - 0.001:
            s = self.t - t0
            x += 0.02 * (v if push[0] + 0.3 <= s < push[1] else 0)
            self.c.feed("turn_rate", 0.0)
            self.c.feed("pose", x, 0.0, 0.0)
            if push[0] <= s < push[1]:
                self.c.feed("mega_line", f"Motor: FootSpeed: {units}")
                self.c.feed("mega_line", "Turnnum: 0")
            self.t += 0.02

    def straight(self, floor, units, v, **k):
        self.c.start(floor, "straight")
        self.drive(units, v, **k)
        return self.c.stop()


@pytest.fixture
def rig(tmp_path):
    return Rig(tmp_path)


def test_record_keep_and_again_on_two_floors(rig):
    garden, home = rig.c.add_floor("Garden"), rig.c.add_floor("Home")
    assert rig.straight(garden, 25, 0.25)["ok"] and rig.heard == [True, False]
    assert rig.c.state(garden)["floor"]["tests"] == {}                 # not yet: the driver has not said yes
    rig.c.keep()
    old = rig.c.state(garden)["floor"]["tests"]["straight"]["values"]["speed"]
    assert old == pytest.approx(0.25, abs=0.02)
    rig.straight(garden, 25, 0.35)
    s = rig.c.state(garden)                                            # old and new, side by side
    assert s["waiting"]["values"]["speed"] > old and s["floor"]["tests"]["straight"]["values"]["speed"] == old
    rig.c.discard()
    assert rig.c.state(garden)["floor"]["tests"]["straight"]["values"]["speed"] == old
    assert rig.c.state(home)["floor"]["tests"] == {} and rig.c.state()["waiting"] is None


def test_a_bad_one_is_not_kept_and_says_why(rig):
    g = rig.c.add_floor("Garden")
    assert not rig.straight(g, 25, 0.25, push=(1.0, 2.0))["ok"]
    with pytest.raises(DriveError, match="too short"):
        rig.c.keep()


def test_apply_and_undo_leave_the_rest_of_nav_alone(rig):
    g = rig.c.add_floor("Garden")
    with pytest.raises(DriveError, match="no test kept"):
        rig.c.apply(g)
    rig.straight(g, 25, 0.25)
    rig.c.keep()
    row = {r["name"]: r for r in rig.c.table(g)}
    assert row["max_speed"]["now"] == 0.35 and row["drive_units_per_mps"]["now"] == 50.0
    rig.c.apply(g)
    new = yaml.safe_load(rig.text)
    assert new["max_speed"] == row["max_speed"]["new"] and new["wander"] == {"max_speed": 0.15} and "# mine" in rig.text and "# m/s" in rig.text
    assert read_drive(rig.c.drive_file)["drive_units_per_mps"] == pytest.approx(100, abs=8)
    assert rig.c.state()["undo"] == "Garden"
    rig.c.undo()
    assert yaml.safe_load(rig.text) == yaml.safe_load(NAV_TEXT) and read_drive(rig.c.drive_file) == {}
    with pytest.raises(DriveError, match="nothing to undo"):
        rig.c.undo()


def test_names_and_the_wrong_moment(rig):
    for bad in ("", "../..", "undo"):
        with pytest.raises(DriveError):
            rig.c.add_floor(bad)
    g = rig.c.add_floor("El  jardín")
    assert rig.c.floors()[0]["name"] == "El jardín"
    with pytest.raises(DriveError, match="already"):
        rig.c.add_floor("El jardín")
    with pytest.raises(DriveError):
        rig.c.start(g, "wheelie")
    with pytest.raises(DriveError, match="nothing"):
        rig.c.stop()
    rig.c.start(g, "straight")
    with pytest.raises(DriveError, match="being recorded"):
        rig.c.start(g, "back")
    with pytest.raises(DriveError, match="being recorded"):
        rig.c.delete_floor(g)
    rig.t += 100
    rig.c.feed("turn_rate", 0.0)                                       # forgotten: it ends by itself
    assert rig.c.state()["recording"] is None and not rig.c.state()["waiting"]["ok"]
    rig.c.delete_floor(g)
    assert rig.c.state()["floors"] == [] and rig.c.state()["waiting"] is None


def test_drive_yaml_out_of_limits_or_broken_is_ignored(tmp_path):
    f = tmp_path / "drive.yaml"
    f.write_text("auto_start: 500\nauto_turn_start: 12\nother: 3\n", encoding="utf-8")
    assert read_drive(str(f)) == {"auto_turn_start": 12}
    f.write_text(": [", encoding="utf-8")
    assert read_drive(str(f)) == {}
    assert set_values("a: 1  # x\n", {"a": 2, "b": 3}) == "a: 2  # x\nb: 3\n" and set_values("a: 1\nb: 2\n", {"a": None}) == "b: 2\n"


def test_while_it_records_the_console_sees_the_measures_and_the_checks(rig):
    g = rig.c.add_floor("Garden")
    rig.c.start(g, "straight")
    first = rig.c.state(g)["recording"]
    assert first["live"] == {} and {c["state"] for c in first["checks"]} == {"wait"}
    rig.drive(25, 0.25, seconds=4.0)
    now = rig.c.state(g)["recording"]
    assert now["live"]["drive"] == 25 and now["live"]["speed"] == pytest.approx(0.25, abs=0.03) and now["checks"][0]["state"] == "ok"
    rig.c.stop()
    assert [c["state"] for c in rig.c.state(g)["waiting"]["checks"]] == ["ok", "ok"]


def test_an_apply_that_is_refused_leaves_nothing_to_undo(rig):
    g = rig.c.add_floor("Garden")
    rig.straight(g, 25, 0.25)
    rig.c.keep()
    rig.c.save_nav = lambda text: (400, {"error": "no"})
    with pytest.raises(DriveError, match="no"):
        rig.c.apply(g)
    assert rig.c.state(g)["undo"] is None and rig.text == NAV_TEXT


def test_it_says_which_floor_is_in_use(rig):
    g, h = rig.c.add_floor("Garden"), rig.c.add_floor("Home")
    rig.straight(g, 25, 0.25)
    rig.c.keep()
    rig.straight(h, 30, 0.35)
    rig.c.keep()
    assert rig.c.state()["in_use"] == []
    rig.c.apply(g)
    assert rig.c.state()["in_use"] == [g]
    rig.c.apply(h)
    assert rig.c.state()["in_use"] == [h]
    rig.c.undo()
    assert rig.c.state()["in_use"] == [g]


def test_calibrated_only_with_every_setting_and_then_edited_by_hand(rig, tmp_path, monkeypatch):
    root = str(tmp_path)
    g = rig.c.add_floor("Garden")
    with pytest.raises(DriveError, match="calibrate R2 first"):
        rig.c.edit({"accel": 0.3})
    rig.straight(g, 25, 0.25)
    rig.c.keep()
    got = rig.c.apply(g)                                               # one test of twelve
    assert got["calibrated"] is None and got["missing"] > 0 and read_calibrated(root) is None
    rows = [{"name": k, "now": 0, "new": {**BRIDGE, **dict.fromkeys(NAV, 0.3), "auto_start": 5}[k]} for k in (*NAV, *BRIDGE)]
    monkeypatch.setattr(rig.c, "table", lambda floor: rows)
    assert rig.c.apply(g)["calibrated"]["name"] == "Garden"
    rig.c.undo()
    assert read_calibrated(root) is None
    rig.c.apply(g)
    for bad in ({}, {"accel": 9}, {"accel": "0.3"}, {"accel": True}, {"nope": 1}, None):
        with pytest.raises(DriveError):
            rig.c.edit(bad)
    rig.c.edit({"accel": 0.4, "auto_start": 0.0})
    assert yaml.safe_load(rig.text)["accel"] == 0.4 and read_drive(rig.c.drive_file)["auto_start"] == 0.0
    rig.c.edit({"accel": 0.45})
    assert read_calibrated(root)["name"] == "Garden (edited)"
    rig.c.undo()
    assert yaml.safe_load(rig.text)["accel"] == 0.4
