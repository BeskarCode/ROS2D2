# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
from r2_dome_tracker.control import status_due


def test_a_change_goes_out_at_once():
    assert status_due("tracking", 10.0, "no face", 9.95)
    assert status_due("track off", 0.0, None, 0.0)          # the first one


def test_the_same_once_a_second():
    assert not status_due("track off", 10.5, "track off", 10.0)
    assert status_due("track off", 11.0, "track off", 10.0)
