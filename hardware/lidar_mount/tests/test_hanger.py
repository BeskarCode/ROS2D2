# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The lidar hanger (lidar_mount.scad, part="hanger"): it renders, the U fits it without touching,
the snap's tooth holds the U down, and the lidar tilts as far as before. Needs OpenSCAD
(OPENSCAD=... or the default Windows path)."""
import os
import pathlib
import subprocess
import tempfile

import pytest

SCAD = pathlib.Path(__file__).resolve().parent.parent / "lidar_mount.scad"
OPENSCAD = os.environ.get("OPENSCAD", r"C:\Program Files\OpenSCAD\openscad.com")
pytestmark = pytest.mark.skipif(not pathlib.Path(OPENSCAD).exists(), reason="no OpenSCAD")


def render(part, **defs):
    """(empty, log) of one part."""
    with tempfile.TemporaryDirectory() as d:
        out = pathlib.Path(d) / "out.stl"
        args = [OPENSCAD, "-o", str(out), "-D", f'part="{part}"']
        for k, v in defs.items():
            args += ["-D", f"{k}={str(v).lower() if isinstance(v, bool) else v}"]
        r = subprocess.run(args + [str(SCAD)], capture_output=True, text=True, timeout=600)
        log = r.stdout + r.stderr
        assert "ERROR" not in log, log[-2000:]
        return "top level object is empty" in log, log


@pytest.mark.parametrize("snap", [True, False])
def test_hanger_renders_as_one_solid(snap):
    empty, log = render("hanger", snap=snap)
    assert not empty
    assert "Simple:        yes" in log or "Simple: yes" in log


@pytest.mark.parametrize("snap", [True, False])
def test_the_u_drops_in_without_touching(snap):
    assert render("check_hanger_u", snap=snap)[0]


CLICKS = {"soft": (1.8, 1.2), "medium": (2.4, 1.6), "hard": (3.0, 3.0)}   # tongue T_T, tooth HOOK_D


@pytest.mark.parametrize("snap", [True, False])
def test_the_m3_heads_reach_their_seats(snap):
    # the snap's low front wall stopped 2 mm above the screws' axis and the heads hit it: notches now
    assert render("check_hanger_screws", snap=snap)[0]


# the hard one, as printed: its front wall and ends 4 mm higher (18), the notches still clear the M3 heads
HARD = {"T_T": 3.0, "HOOK_D": 3.0, "H_LIP": 18}


@pytest.mark.parametrize("check", ["check_hanger_screws", "check_hanger_u"])
def test_hard_with_the_higher_wall_lets_screws_and_u_in(check):
    assert render(check, **HARD)[0]


def test_hard_with_the_higher_wall_holds_the_u_down():
    assert not render("check_hanger_lift", **HARD)[0]


@pytest.mark.parametrize("standoff,tilt", [(25, -27), (15, -14), (15, 45)])
def test_hard_with_the_higher_wall_lets_the_lidar_tilt(standoff, tilt):
    assert render("check_hanger_tilt", STANDOFF=standoff, tilt=tilt, **HARD)[0]


def test_the_plain_one_lets_the_u_lift():
    assert render("check_hanger_lift", snap=False)[0]


@pytest.mark.parametrize("click", CLICKS)
def test_every_click_holds_the_u_down_and_lets_it_in(click):
    t, d = CLICKS[click]
    assert not render("check_hanger_lift", T_T=t, HOOK_D=d)[0]
    assert render("check_hanger_u", T_T=t, HOOK_D=d)[0]


@pytest.mark.parametrize("standoff,tilt", [(25, -27), (25, 45), (15, -14), (15, 45)])
def test_the_lidar_tilts_as_far_as_before(standoff, tilt):
    # the README's limits (long U about 27 deg down, short about 14), and 45 up
    assert render("check_hanger_tilt", STANDOFF=standoff, tilt=tilt)[0]


# ---- near: the short U's size with its slot 1 cm nearer the web (STANDOFF=5 SLOT_SHIFT=10), and its
# hanger with a 1.5 mm front wall and tongue (a wider tongue for the same click)
NEAR = {"STANDOFF": 5, "SLOT_SHIFT": 10}
NEAR_HANGER = {"H_FRONT": 1.5, "T_T": 1.5, "T_W": 20}


def test_near_u_is_as_long_as_the_short_one():
    import re
    def size(log_defs):
        with tempfile.TemporaryDirectory() as d:
            out = pathlib.Path(d) / "u.stl"
            args = [OPENSCAD, "-o", str(out), "-D", 'part="u"']
            for k, v in log_defs.items():
                args += ["-D", f"{k}={v}"]
            subprocess.run(args + [str(SCAD)], capture_output=True, text=True, timeout=600, check=True)
            zs = [float(m.group(1)) for m in re.finditer(r"vertex \S+ \S+ (\S+)", out.read_text())]
            return round(max(zs) - min(zs), 2)
    assert size(NEAR) == size({"STANDOFF": 15})


@pytest.mark.parametrize("snap", [True, False])
def test_near_u_drops_into_the_near_hanger(snap):
    assert render("check_hanger_u", snap=snap, **NEAR, **NEAR_HANGER)[0]


def test_near_click_holds_the_u_down():
    assert not render("check_hanger_lift", **NEAR, **NEAR_HANGER)[0]


@pytest.mark.parametrize("snap,tilt", [(True, -8), (False, -8), (True, 45), (False, 45)])
def test_near_lidar_tilts_with_the_near_hanger(snap, tilt):
    assert render("check_hanger_tilt", snap=snap, tilt=tilt, **NEAR, **NEAR_HANGER)[0]


def test_near_lidar_hits_the_usual_hanger_sooner():
    # why the near U needs the near hanger: the 3 mm front wall stops it at about -4
    assert not render("check_hanger_tilt", tilt=-6, **NEAR)[0]
