# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import json

from r2_web.heartbeat import heartbeat_json


def test_scan_age_and_time():
    assert json.loads(heartbeat_json(1000.9, 50.0, 49.93)) == {"t": 1000, "scan_age": 0.07}


def test_no_scan_yet():
    assert json.loads(heartbeat_json(1000.0, 50.0, None)) == {"t": 1000, "scan_age": None}
