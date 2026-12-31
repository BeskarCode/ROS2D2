# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import json
from pathlib import Path

from r2_nav.drive_store import DriveCalibration
from r2_web.drive_api import drive_get, drive_post


def test_the_api(tmp_path):
    c = DriveCalibration(lambda: ("max_speed: 0.3\n", {"max_speed": 0.3}), lambda t: (200, {}), root=str(tmp_path))
    post = lambda auto=False, **b: drive_post(c, json.dumps(b), lambda: auto)
    assert post(do="floor", name="Garden") == (200, {"floor": "garden"})
    assert drive_get(c, "/api/drive?floor=garden")[1]["floor"]["name"] == "Garden"
    assert drive_get(c, "/api/drive?floor=moon")[0] == 404 and len(drive_get(c, "/api/drive")[1]["tests"]) == 12
    assert post(auto=True, do="start", floor="garden", test="still")[0] == 409      # never while R2 drives itself
    assert post(do="start", floor="garden", test="still") == (200, {"ok": True})
    assert post(do="stop")[1]["ok"] is False                                        # nothing heard
    assert post(do="keep")[0] == 400 and post(do="discard")[0] == 200
    assert post(do="apply", floor="garden")[0] == 400 and post(do="dance")[0] == 400
    assert drive_post(c, b"[", lambda: False)[0] == 400 and drive_post(c, b"[]", lambda: False)[0] == 400


def test_the_server_has_the_routes():
    src = Path(__file__).parents[1].joinpath("r2_web/web_server_node.py").read_text(encoding="utf-8")
    assert "drive_get(" in src and "drive_post(" in src and '"/odom_rf2o"' in src
