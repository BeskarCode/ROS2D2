# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
# python -m pytest setup/test  (not as root: see the last test). r2-mode is a shell script: it runs with
# sh on a temporary settings file (its test seam: R2_MODE_FILE with no SUDO_USER).
import os
import subprocess

import pytest

R2_MODE = os.path.join(os.path.dirname(__file__), "..", "r2-mode")
START = 'R2D2_ARGS="sim:=true slam:=mapping"\n'

# Windows hands arguments to an MSYS sh through one command line: newlines, quotes and globs do not
# arrive as they were. The script runs on the Pi (dash); run these in Linux (the ros2d2-dev image).
pytestmark = pytest.mark.skipif(os.name == "nt", reason="needs a Linux sh to pass arguments unchanged")


def r2_mode(tmp_path, *args, sudo_user=None, start=START):
    f = tmp_path / "r2d2"
    f.write_text(start)
    env = {k: v for k, v in os.environ.items() if k != "SUDO_USER"}
    env["R2_MODE_FILE"] = str(f)
    if sudo_user:
        env["SUDO_USER"] = sudo_user
    p = subprocess.run(["sh", R2_MODE, *args], env=env, capture_output=True, text=True)
    return p.returncode, f.read_text()


def test_slam_check():
    p = subprocess.run(["sh", R2_MODE, "slam-check"], env={**os.environ, "R2_MODE_FILE": os.devnull},
                       capture_output=True, text=True)
    assert p.returncode == 0


def test_localize_keeps_the_other_arguments(tmp_path):
    code, text = r2_mode(tmp_path, "slam-localize", "casa")
    assert code == 0 and 'R2D2_ARGS="sim:=true slam:=localize map:=casa"' in text


def test_localize_replaces_the_map(tmp_path):
    code, text = r2_mode(tmp_path, "slam-localize", "garaje-2",
                         start='# settings\nR2D2_ARGS="map:=casa slam:=localize lidar:=sim"\n')
    assert code == 0 and text == '# settings\nR2D2_ARGS="lidar:=sim slam:=localize map:=garaje-2"\n'


def test_mapping_drops_the_map(tmp_path):
    code, text = r2_mode(tmp_path, "slam-mapping", start='R2D2_ARGS="slam:=localize map:=casa pico:=false"\n')
    assert code == 0 and text == 'R2D2_ARGS="pico:=false slam:=mapping"\n'


def test_slam_off_removes_slam_and_map(tmp_path):
    code, text = r2_mode(tmp_path, "slam-off")
    assert code == 0 and 'R2D2_ARGS="sim:=true"' in text


def test_sim_and_real_keep_the_map(tmp_path):
    code, text = r2_mode(tmp_path, "real")
    assert code == 0 and text == 'R2D2_ARGS="slam:=mapping"\n'


def test_the_test_seam_never_restarts(tmp_path):
    f = tmp_path / "r2d2"
    f.write_text(START)
    env = {k: v for k, v in os.environ.items() if k != "SUDO_USER"}
    env["R2_MODE_FILE"] = str(f)
    p = subprocess.run(["sh", R2_MODE, "slam-off"], env=env, capture_output=True, text=True)
    assert p.returncode == 0 and "restart skipped (test)" in p.stdout


@pytest.mark.parametrize("name", [
    "",                     # empty
    "../etc", "..", "a/b", "/etc/passwd",          # dots and slashes
    "Casa",                 # upper case
    "a b", "a\tb",          # spaces
    "x" * 33,               # over-long (32 is the limit)
    "casa\nfoo", "casa\n", "\ncasa",                # newlines
    "-casa", "-", "_casa",  # leading '-' or '_' (an option, or not what map_name_ok takes)
    "'casa'", '"casa"', "ca`id`sa", "$(id)", "casa;reboot", "casa|x", "casa&",   # quotes, shell
    "*", "ca?a", "[a]", "casa*",                    # globs
    "map:=x", "casa map:=y", "é",                   # another argument, non-ASCII
])
def test_a_bad_map_name_is_refused_and_nothing_is_written(tmp_path, name):
    f = tmp_path / "r2d2"
    f.write_text(START)
    env = {k: v for k, v in os.environ.items() if k != "SUDO_USER"}
    env["R2_MODE_FILE"] = str(f)
    p = subprocess.run(["sh", R2_MODE, "slam-localize", name], env=env, capture_output=True, text=True)
    assert p.returncode == 1 and f.read_text() == START
    assert "r2-mode: bad map name" in p.stdout


def test_the_longest_name_is_taken(tmp_path):
    code, text = r2_mode(tmp_path, "slam-localize", "a" * 32)
    assert code == 0 and f'map:={"a" * 32}"' in text


def test_extra_or_missing_arguments_are_refused(tmp_path):
    assert r2_mode(tmp_path, "slam-localize", "casa", "sim:=false") == (1, START)
    assert r2_mode(tmp_path, "slam-localize") == (1, START)
    assert r2_mode(tmp_path, "slam-mapping", "x") == (1, START)
    assert r2_mode(tmp_path, "slam-off", "x") == (1, START)
    assert r2_mode(tmp_path, "slam-check", "x") == (1, START)
    assert r2_mode(tmp_path, "slam-wipe") == (1, START)


@pytest.mark.skipif(not hasattr(os, "geteuid") or os.geteuid() == 0,
                    reason="as root it would write the real /etc/default/r2d2")
def test_under_sudo_the_test_file_is_never_used(tmp_path):
    assert r2_mode(tmp_path, "slam-off", sudo_user="r2") == (1, START)     # not root: "run it with sudo"
