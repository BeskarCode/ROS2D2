# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
# python -m pytest setup/test  (not as root). r2-clock checks its argument before it asks for root, so a
# bad one is refused here and a good one gets as far as "run it with sudo".
import os
import subprocess

import pytest

R2_CLOCK = os.path.join(os.path.dirname(__file__), "..", "r2-clock")
pytestmark = pytest.mark.skipif(os.name == "nt", reason="needs a Linux sh to pass arguments unchanged")


def r2_clock(*args):
    p = subprocess.run(["sh", R2_CLOCK, *args], capture_output=True, text=True)
    return p.returncode, p.stdout.strip()


@pytest.mark.parametrize("arg", ["", "abc", "17895709", "1789570948.9", "-1789570948", "1789570948;reboot",
                                 "1700000000", "4200000000", "1789570948 1"])
def test_set_refuses_anything_but_a_time_from_2026_to_2099(arg):
    code, out = r2_clock("set", arg)
    assert code == 1 and "r2-clock: set takes" in out


def test_a_good_time_still_needs_root():
    assert os.geteuid() != 0, "run the tests as a normal user"
    code, out = r2_clock("set", "1789570948")
    assert code == 1 and "sudo" in out


def test_unknown_action():
    code, out = r2_clock("now")
    assert code == 1 and "use check or set" in out
