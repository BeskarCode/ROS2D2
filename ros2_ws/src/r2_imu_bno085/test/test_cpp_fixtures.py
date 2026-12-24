# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The C++ IMU node (r2_imu_bno085_cpp) is checked against cases this package's Python makes
(its test/make_fixtures.py). Change rvc, calib or imustate here and this says to make them again."""
import pathlib
import subprocess
import sys

MAKE = pathlib.Path(__file__).resolve().parents[2] / "r2_imu_bno085_cpp" / "test" / "make_fixtures.py"


def test_the_cpp_fixtures_are_up_to_date():
    r = subprocess.run([sys.executable, str(MAKE), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, (r.stdout + r.stderr) + "\n-> run: python3 " + str(MAKE)
