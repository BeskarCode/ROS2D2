# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import json
from pathlib import Path

from r2_nav.drive_store import DriveCalibration
from r2_nav.saved_settings import SavedSettings
from r2_web.drive_api import drive_get, drive_post, saved_post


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
    assert post(auto=True, do="edit", values={})[0] == 409 and post(do="edit", values={"accel": 0.3})[0] == 400   # not calibrated
    assert drive_post(c, b"[", lambda: False)[0] == 400 and drive_post(c, b"[]", lambda: False)[0] == 400


def test_the_saved_settings(tmp_path):
    text = ["max_speed: 0.3\n"]
    s = SavedSettings(lambda: text[0], lambda t: (text.__setitem__(0, t), (200, {}))[1], str(tmp_path))
    post = lambda auto=False, **b: saved_post(s, json.dumps(b), lambda: auto)
    assert post(auto=True, do="save", name="Good") == (200, {"id": "good"})         # saving is always fine
    assert post(do="save", name="Good")[0] == 400 and post(do="save", name="Good", replace=True)[0] == 200
    text[0] = "max_speed: 0.2\n"
    assert post(auto=True, do="load", id="good")[0] == 409
    assert post(do="load", id="good") == (200, {"changes": [{"name": "max_speed", "now": 0.2, "saved": 0.3}]}) and "0.3" in text[0]
    out = post(auto=True, do="export", id="good")[1]["file"]
    assert post(do="import", file=out)[0] == 400 and post(do="import", file=out, replace=True) == (200, {"id": "good"})
    assert post(do="import", file="x")[0] == 400
    assert post(do="delete", id="good") == (200, {"ok": True}) and post(do="delete", id="good")[0] == 400


def test_the_server_has_the_routes():
    src = Path(__file__).parents[1].joinpath("r2_web/web_server_node.py").read_text(encoding="utf-8")
    assert "drive_get(" in src and "drive_post(" in src and "saved_post(" in src and '"/odom_rf2o"' in src
