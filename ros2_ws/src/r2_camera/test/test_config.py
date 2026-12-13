# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import pytest

from r2_camera.config import load_cameras, node_params, spread


def write(tmp_path, text):
    p = tmp_path / "cameras.yaml"
    p.write_text(text, encoding="utf-8")
    return str(p)


def test_named_cameras_keep_their_order_and_get_defaults(tmp_path):
    cams = load_cameras(write(tmp_path, "left:\n  source: /dev/video0\n  yaw_deg: -30\nright:\n  source: 2\n"))
    assert list(cams) == ["left", "right"]
    assert cams["left"]["yaw_deg"] == -30 and cams["left"]["hfov_deg"] == 60.0
    assert cams["right"]["yaw_deg"] == 0.0


def test_auto_numbers_the_cameras_and_spreads_them(tmp_path):
    path = write(tmp_path, "auto:\n  hfov_deg: 70\n  spread_deg: 60\n  width: 640\n")
    cams = load_cameras(path, found=["/dev/v4l/by-path/port1", "/dev/v4l/by-path/port2"])
    assert list(cams) == ["cam1", "cam2"]
    assert cams["cam1"]["yaw_deg"] == pytest.approx(-30) and cams["cam2"]["yaw_deg"] == pytest.approx(30)
    assert cams["cam2"]["source"] == "/dev/v4l/by-path/port2"
    assert cams["cam1"]["hfov_deg"] == 70 and cams["cam1"]["width"] == 640


def test_auto_with_one_camera_looks_ahead(tmp_path):
    cams = load_cameras(write(tmp_path, "auto:\n"), found=["/dev/v4l/by-path/port1"])
    assert cams["cam1"]["yaw_deg"] == 0.0


def test_auto_with_no_camera_is_empty(tmp_path):
    assert load_cameras(write(tmp_path, "auto:\n"), found=[]) == {}


def test_spread_three():
    assert spread(3, 120) == [-60.0, 0.0, 60.0]


def test_node_params_drop_the_geometry():
    assert node_params({"source": 0, "yaw_deg": 5, "hfov_deg": 60, "width": 640}) == {"source": "0", "width": 640}


def test_node_params_camera_that_finds_faces_sends_video_on_demand():
    assert node_params({"source": "http://cam/stream", "detect": "camera"})["on_demand"] is True
    assert "on_demand" not in node_params({"source": 0})
    assert node_params({"source": "x", "detect": "camera", "on_demand": False})["on_demand"] is False


def test_fps_comes_from_the_profile_unless_written():
    import os
    from r2_camera.config import apply_profile
    from r2_camera.source import DEFAULT_FPS
    from r2_sensors.hardware import capabilities
    path = os.path.join(os.path.dirname(__file__), "..", "config", "cameras.yaml")
    cam = load_cameras(path, found=["/dev/v4l/by-path/port1"])["cam1"]
    assert "fps" not in cam                                        # auto no longer fixes it
    assert DEFAULT_FPS == 15
    assert apply_profile(cam, capabilities("pi4"))["fps"] == 15    # the user's decision for the Pi 4
    assert apply_profile(cam, capabilities("pi5_8gb"))["fps"] == 30
    assert apply_profile({**cam, "fps": 20}, capabilities("pi5_8gb"))["fps"] == 20


def test_a_written_fps_above_the_profile_is_reported(tmp_path):
    from r2_camera.config import fps_warnings
    from r2_sensors.hardware import capabilities
    video = tmp_path / "clip.mp4"; video.write_bytes(b"x")
    cams = {"cam1": {"source": "/dev/v4l/by-path/port1", "fps": 30},
            "cam2": {"source": "/dev/v4l/by-path/port2"},                 # no fps written: the profile's
            "cam3": {"source": "/dev/v4l/by-path/port3", "fps": 15},
            "bench": {"source": str(video), "fps": 30}}                   # a file keeps its own pace
    w = fps_warnings(cams, capabilities("pi4"), "/home/r2/.config/ros2d2/cameras.yaml")
    assert len(w) == 1 and w[0].startswith("cam1: fps 30 in /home/r2/.config/ros2d2/cameras.yaml is above this hardware's 15")
    assert fps_warnings(cams, capabilities("pi5_8gb"), "x") == []
