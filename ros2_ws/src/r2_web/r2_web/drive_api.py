# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""/api/drive: the drive calibration (r2_nav.drive_store) for the console. No ROS here.

  GET  ?floor=<id>                         the tests, the floors, what is recorded or waiting for a yes
  POST {"do": "floor", "name": "Garden"}   a new floor -> {"floor": id}
       {"do": "delete", "floor": id}
       {"do": "start", "floor": id, "test": id}, then {"do": "stop"} -> what was measured
       {"do": "keep"} or {"do": "discard"}
       {"do": "apply", "floor": id}, {"do": "undo"}"""
import json
import urllib.parse

from r2_nav.drive_store import DriveError


def drive_get(drive, path):
    floor = (urllib.parse.parse_qs(urllib.parse.urlsplit(path).query).get("floor") or [None])[0]
    try:
        return 200, drive.state(floor)
    except DriveError as e:
        return 404, {"error": str(e)}


def drive_post(drive, raw, autonomous):
    try:
        b = json.loads(raw)
        do = b["do"]
    except (ValueError, KeyError, TypeError) as e:
        return 400, {"error": f"not understood: {e}"}
    if do in ("start", "apply", "undo") and autonomous():
        return 409, {"error": "R2 is driving by itself: switch the mode off first"}
    s = lambda k: str(b.get(k, ""))
    todo = {"floor": lambda: {"floor": drive.add_floor(s("name"))}, "delete": lambda: drive.delete_floor(s("floor")),
            "start": lambda: drive.start(s("floor"), s("test")), "stop": drive.stop, "keep": drive.keep,
            "discard": drive.discard, "apply": lambda: drive.apply(s("floor")), "undo": drive.undo}
    if do not in todo:
        return 400, {"error": f"no such thing: {do}"}
    try:
        return 200, todo[do]() or {"ok": True}
    except DriveError as e:
        return 400, {"error": str(e)}
