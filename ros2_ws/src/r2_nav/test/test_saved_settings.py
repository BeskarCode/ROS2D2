# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Settings saved under a name and brought back."""
import pytest

from r2_nav.drive_store import DriveError, read_drive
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
