# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""tools/replay_run.py on a real bag: a 3.4 s Go forward recorded by run_recorder in the simulator
(Pi 5, 2026-12-24), fixtures/run_small.mcap."""
import os
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "ros2_ws", "src")
for p in ("r2_nav", "r2_sensors", "r2_sim", "r2_shadow_bridge"):
    sys.path.insert(0, os.path.join(SRC, p))
pytest.importorskip("mcap_ros2.decoder")
sys.path.insert(0, HERE)
import replay_run  # noqa: E402

BAG = os.path.join(HERE, "fixtures", "run_small.mcap")


def test_it_reads_a_small_recorded_mcap():
    msgs = list(replay_run.read_mcap(BAG))
    topics = {m[0] for m in msgs}
    assert {"/r2/mode", "/nav/state", "/scan", "/odom", "/foot/loop"} <= topics
    assert all(isinstance(m[2], dict) for m in msgs)
    assert [m[1] for m in msgs] == sorted(m[1] for m in msgs)
    scan = next(m[2] for m in msgs if m[0] == "/scan")
    assert isinstance(scan["ranges"], list) and "angle_increment" in scan


def test_the_report_names_the_run_and_its_ticks(capsys):
    assert replay_run.main([BAG]) == 0
    out = capsys.readouterr().out
    assert "forward" in out and "ticks" in out


def test_csv_out(tmp_path):
    csv = tmp_path / "out.csv"
    assert replay_run.main([BAG, "--csv", str(csv)]) == 0
    head = csv.read_text().splitlines()[0]
    assert head == "t,rec_state,new_state,rec_v,new_v,rec_w,new_w,why"


def test_without_mcap_it_says_what_to_install():
    code = ("import builtins, runpy, sys\n"
            "real = builtins.__import__\n"
            "def fake(name, *a, **k):\n"
            "    if name.startswith('mcap'): raise ImportError(name)\n"
            "    return real(name, *a, **k)\n"
            "builtins.__import__ = fake\n"
            f"sys.argv = ['replay_run.py', {BAG!r}]\n"
            f"runpy.run_path({os.path.join(HERE, 'replay_run.py')!r}, run_name='__main__')\n")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert r.returncode != 0 and "pip install mcap mcap-ros2-support" in (r.stdout + r.stderr)
