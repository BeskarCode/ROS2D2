# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Which map runs: no map, building one, or localizing on a saved one. One small file says it
(~/.config/ros2d2/map.json: {"slam", "map", "args"}): the web console writes it and the launch, which looks
at it every second (map_launch), changes only the map's nodes. Pure: no ROS, no launch.

args is what slam:= and map:= said when ROS2D2 started. The choice stays after a restart while they are
the same; once they change (by hand, or r2-mode), they win."""
import json
import os

from r2_nav.slam_plan import MODES, map_name_ok

PATH = os.path.expanduser("~/.config/ros2d2/map.json")
OFF = {"slam": "off", "map": ""}


def clean(slam, name):
    """{"slam", "map"}, or None when it is no choice at all (localize needs a good name; the others take none)."""
    if slam not in MODES or (slam == "localize" and not map_name_ok(name)):
        return None
    return {"slam": slam, "map": name if slam == "localize" else ""}


def _read(path):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError, RecursionError):
        return {}
    return d if isinstance(d, dict) else {}


def read(path=PATH):
    """The choice in the file, or None when there is none that can be used."""
    d = _read(path)
    return clean(d.get("slam"), d.get("map"))


def _write(path, d):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f)
        f.write("\n")
    os.replace(tmp, path)


def choose(slam, name, path=PATH):
    """The console's choice: the launch takes it within a second. OSError when it cannot be written."""
    _write(path, {**clean(slam, name), "args": _read(path).get("args")})


def at_start(slam, name, path=PATH):
    """What to run when ROS2D2 starts with slam:=slam map:=name: the last choice, if the arguments are the
    same as when it was made; else the arguments, which become the choice."""
    args = {"slam": slam, "map": name}
    now = read(path)
    if now is not None and _read(path).get("args") == args:
        return now
    now = clean(slam, name) or dict(OFF)
    try:
        _write(path, {**now, "args": args})
    except OSError:
        pass                                   # it runs all the same; the console says it cannot switch
    return now
