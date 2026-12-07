# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
from r2_camera.info import info_due


def test_first_one_goes_out():
    assert info_due((480, 640), None, 10.0, None)


def test_same_size_once_a_second():
    assert not info_due((480, 640), (480, 640), 10.5, 10.0)
    assert info_due((480, 640), (480, 640), 11.0, 10.0)


def test_a_new_size_goes_out_at_once():
    assert info_due((720, 1280), (480, 640), 10.1, 10.0)
