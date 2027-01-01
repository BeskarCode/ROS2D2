# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Settings saved under a name and brought back."""
import json
from pathlib import Path

import pytest

from r2_nav.drive_store import DriveError, as_calibrated, read_calibrated, read_drive, write_calibrated
from r2_nav.nav_core import NavConfigError, parse_nav
from r2_nav.saved_settings import BEFORE, SavedSettings


class Rig:
    def __init__(self, root):
        self.text, self.t, self.drive = "# mine\nmax_speed: 0.3\nwander:\n  radius: 2\n", 0, root / "drive.yaml"
        self.s = SavedSettings(lambda: self.text, self.save, str(root), self.clock)

    def clock(self):
        self.t += 1
        return self.t

    def save(self, text):
        try:
            parse_nav(text)
        except NavConfigError as e:
            return 400, {"error": str(e)}
        self.text = text
        return 200, {}


@pytest.fixture
def rig(tmp_path):
    return Rig(tmp_path)


def test_back_to_the_good_ones(rig):
    good = rig.s.save("Garden, good")
    old = rig.text
    rig.text = "max_speed: 0.35\nwander:\n  radius: 3\n"
    rig.drive.write_text("auto_turn_start: 20.0\n")
    ch = {c["name"]: (c["now"], c["saved"]) for c in rig.s.list()[0]["changes"]}
    assert ch == {"max_speed": (0.35, 0.3), "wander.radius": (3, 2), "auto_turn_start": (20.0, 14.0)}
    assert len(rig.s.load(good)) == 3
    assert rig.text == old and read_drive(str(rig.drive)) == {}           # the comments too
    before, saved = rig.s.list()
    assert before["name"] == BEFORE and saved["changes"] == [] and len(before["changes"]) == 3
    rig.s.load(before["id"])                                              # and forward again
    assert rig.text.startswith("max_speed: 0.35") and read_drive(str(rig.drive)) == {"auto_turn_start": 20.0}


def test_names(rig):
    rig.s.save("Home")
    with pytest.raises(DriveError, match="already"):
        rig.s.save("home")
    rig.text = "max_speed: 0.2\n"
    assert rig.s.save("Home", replace=True) == "home" and rig.s.list()[0]["changes"] == []
    for bad in ("", "../..", "???"):
        with pytest.raises(DriveError, match="name"):
            rig.s.save(bad)
    rig.s.delete("home")
    assert rig.s.list() == []
    for f in (rig.s.delete, rig.s.load):
        with pytest.raises(DriveError, match="no saved settings"):
            f("home")


def test_one_that_does_not_fit_touches_nothing(rig):
    good = rig.text = "max_speed: 0.3\n"
    id_ = rig.s.save("Old")
    p = rig.s._path(id_)
    with open(p, encoding="utf-8") as f:
        t = f.read()
    with open(p, "w", encoding="utf-8") as f:
        f.write(t.replace("max_speed", "old_thing"))
    assert "old_thing" in rig.s.list()[0]["error"]
    with pytest.raises(DriveError, match="old_thing"):
        rig.s.load(id_)
    assert rig.text == good and len(rig.s.list()) == 1


def test_export_and_import(rig, tmp_path):
    root = str(tmp_path)
    write_calibrated(root, {"name": "Garden", "at": 5})
    rig.drive.write_text("auto_turn_start: 20.0\n")
    out = rig.s.export(rig.s.save("Mine"))
    rig.s.delete("mine")
    rig.text = "max_speed: 0.2\n"
    assert rig.s.import_(out) == "mine" and read_calibrated(root)["name"] == "Garden"      # only kept
    with pytest.raises(DriveError, match="already"):
        rig.s.import_(out)
    rig.s.load("mine")                                                                     # another droid's
    assert rig.text == out["nav"] and read_drive(str(rig.drive)) == {"auto_turn_start": 20.0} and read_calibrated(root) is None
    rows = {r["id"]: r for r in rig.s.list()}
    assert not rows["mine"]["calibrated"] and rows["before-the-last-load"]["calibrated"]
    assert rows["mine"]["values"] == rig.s.now() and rows["before-the-last-load"]["values"]["max_speed"] == 0.2
    rig.s.load("before-the-last-load")
    assert read_calibrated(root)["name"] == "Garden"
    rig.s.import_(out, this_droid=True, replace=True)
    rig.s.load("mine")
    assert read_calibrated(root) == {"name": "Garden", "at": 5}
    write_calibrated(root, None)
    rig.s.import_(out, this_droid=True, replace=True)                                      # in use already
    assert read_calibrated(root)["name"] == "Garden"
    for bad in (None, {}, {**out, "drive": {"auto_start": 500}}, {**out, "nav": "nothing: 1\n"}, {**out, "nav": 3}, {**out, "name": "../.."}):
        with pytest.raises(DriveError):
            rig.s.import_(bad, replace=True)


def test_our_own_settings_in_the_repository_fit_this_version(rig):
    files = list((Path(__file__).parents[4] / "setup" / "droids").glob("*.json"))
    assert files
    for f in files:
        d = json.loads(f.read_text(encoding="utf-8"))
        assert rig.s.import_(d, this_droid=True) and as_calibrated(d["calibrated"])
