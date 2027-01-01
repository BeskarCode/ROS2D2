# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""/api/drive: the drive calibration (r2_nav.drive_store) for the console. No ROS here.

  GET  ?floor=<id>                         the tests, the floors, what is recorded or waiting for a yes
  POST {"do": "floor", "name": "Garden"}   a new floor -> {"floor": id}
       {"do": "delete", "floor": id}
       {"do": "start", "floor": id, "test": id}, then {"do": "stop"} -> what was measured
       {"do": "keep"} or {"do": "discard"}
       {"do": "apply", "floor": id}, {"do": "undo"}
       {"do": "edit", "values": {"accel": 0.3}}   by hand, only once calibrated and inside the limits

/api/saved: the settings saved under a name (r2_nav.saved_settings).

  GET                                      {"saved": [{id, name, at, changes, values, calibrated}], "now": {name: value}},
                                           newest first
  POST {"do": "save", "name": "Garden", "replace": false}, {"do": "load", "id": id}, {"do": "delete", "id": id}
       {"do": "export", "id": id} -> {"file": {...}}
       {"do": "import", "file": {...}, "this_droid": false, "replace": false}

/api/calibrated: GET {"calibrated": {"name", "at"} or null}: null, no automatic mode starts"""
import json
import urllib.parse

from r2_nav.drive_store import DriveError


def drive_get(drive, path):
    floor = (urllib.parse.parse_qs(urllib.parse.urlsplit(path).query).get("floor") or [None])[0]
    try:
        return 200, drive.state(floor)
    except DriveError as e:
        return 404, {"error": str(e)}


def _post(raw, autonomous, still, todo):
    """todo(b, s) -> {what: function}; those in still only with no automatic mode driving."""
    try:
        b = json.loads(raw)
        do = b["do"]
    except (ValueError, KeyError, TypeError) as e:
        return 400, {"error": f"not understood: {e}"}
    if do in still and autonomous():
        return 409, {"error": "R2 is driving by itself: switch the mode off first"}
    can = todo(b, lambda k: str(b.get(k, "")))
    if do not in can:
        return 400, {"error": f"no such thing: {do}"}
    try:
        return 200, can[do]() or {"ok": True}
    except DriveError as e:
        return 400, {"error": str(e)}


def drive_post(drive, raw, autonomous):
    return _post(raw, autonomous, ("start", "apply", "undo", "edit"), lambda b, s: {
            "floor": lambda: {"floor": drive.add_floor(s("name"))}, "delete": lambda: drive.delete_floor(s("floor")),
            "start": lambda: drive.start(s("floor"), s("test")), "stop": drive.stop, "keep": drive.keep,
            "discard": drive.discard, "apply": lambda: drive.apply(s("floor")), "undo": drive.undo,
            "edit": lambda: drive.edit(b.get("values"))})


def saved_post(saved, raw, autonomous):
    return _post(raw, autonomous, ("load",), lambda b, s: {
        "save": lambda: {"id": saved.save(s("name"), b.get("replace") is True)}, "delete": lambda: saved.delete(s("id")),
        "load": lambda: {"changes": saved.load(s("id"))}, "export": lambda: {"file": saved.export(s("id"))},
        "import": lambda: {"id": saved.import_(b.get("file"), b.get("this_droid") is True, b.get("replace") is True)}})
