# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
# python -m pytest setup/test/test_setup_nav2.py. setup_r2_brain.sh is never run here: these read its Nav2
# block, run its gate (the Python one-liner) per profile and compare its packages with the Dockerfile's.
import os
import re
import subprocess
import sys

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
SETUP = os.path.join(ROOT, "setup", "setup_r2_brain.sh")
DOCKERFILE = os.path.join(ROOT, "docker", "Dockerfile")
NAV2 = {"nav2-controller", "nav2-planner", "nav2-navfn-planner", "nav2-behaviors", "nav2-bt-navigator",
        "nav2-waypoint-follower", "nav2-collision-monitor", "nav2-lifecycle-manager",
        "nav2-regulated-pure-pursuit-controller", "nav2-msgs"}


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def _nav2_block():
    text = _read(SETUP)
    start = text.index('log "Nav2 tier')
    return text[start:text.index('log "', start + 1)]


def _gate_code():
    return re.search(r"NAV2_GATE=.*?python3 -c '([^']*)'", _nav2_block()).group(1)


@pytest.mark.parametrize("profile,runs", [("pi4", "False"), ("pi5_8gb", "True"), ("sim", "True")])
def test_the_gate_asks_the_hardware_profile(tmp_path, profile, runs):
    env = {**os.environ, "PYTHONPATH": os.path.join(ROOT, "ros2_ws", "src", "r2_sensors"),
           "HOME": str(tmp_path), "R2_HW_PROFILE": profile}
    out = subprocess.run([sys.executable, "-c", _gate_code()], env=env, capture_output=True, text=True)
    assert out.returncode == 0 and out.stdout.strip() == runs


def test_setup_and_the_dockerfile_install_the_same_loose_nav2_packages():
    setup = set(re.findall(r"ros-\$\{ROS_DISTRO\}-(nav2-[a-z-]+)", _nav2_block()))
    docker = set(re.findall(r"ros-jazzy-(nav2-[a-z-]+)", _read(DOCKERFILE)))
    assert setup == docker == NAV2


def test_never_the_metapackage_nor_bringup():
    for text in (_nav2_block(), _read(DOCKERFILE)):
        assert not re.search(r"ros-[$a-z{}_]+-(navigation2|nav2-bringup)\b", text)


def test_apt_failing_leaves_the_light_tier():
    block = _nav2_block()
    assert 'if [[ "$NAV2_GATE" == "True" ]]' in block and "if ! apt-get install" in block and "WARNING" in block
