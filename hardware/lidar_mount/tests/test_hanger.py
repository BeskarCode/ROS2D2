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


CLICKS = {"soft": (1.8, 1.2), "medium": (2.4, 1.6), "hard": (3.0, 2.0)}   # tongue T_T, tooth HOOK_D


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
