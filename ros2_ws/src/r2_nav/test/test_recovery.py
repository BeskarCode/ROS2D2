# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The recovery ladder of Go forward, Patrol and Free roam: wait, back up if it can see behind, then
hand over to the slow search turn."""
import pytest

from r2_nav.recovery import RecoveryLadder


def test_waits_then_reverses_then_hands_over():
    lad = RecoveryLadder(wait_s=1.5, reverse_max=0.30); lad.start(0.0)
    rungs = [lad.step(i / 10, 0.1, False, True) for i in range(40)]
    assert [r.state for r in rungs[:15]] == ["waiting"] * 15 and all(r.hard_stop and r.v == 0 for r in rungs[:15])
    assert rungs[15].state == "reversing" and rungs[15].v == pytest.approx(-0.15)
    assert rungs[35] is None                                  # 0.30 m at 0.15 m/s = 2 s


def test_no_reverse_without_a_view_behind():
    lad = RecoveryLadder(1.5, 0.30); lad.start(0.0)
    assert [lad.step(i / 10, 0.1, False, False) for i in range(16)][-1] is None


def test_ends_as_soon_as_the_front_clears():
    lad = RecoveryLadder(1.5, 0.30); lad.start(0.0); assert lad.step(0.1, 0.1, True, True) is None


def test_skip_wait_starts_reversing():
    lad = RecoveryLadder(1.5, 0.30); lad.start(0.0, skip_wait=True); assert lad.step(0.0, 0.1, False, True).state == "reversing"
