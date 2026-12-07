# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""/web/heartbeat: once a second, so the pages (and the rosbridge watchdog) know messages get
through. It also carries how long ago the last /scan came, for the status bar's lidar pill:

    {"t": 1796635250, "scan_age": 0.07}      scan_age null = no scan since the console started
"""
import json


def heartbeat_json(wall, now, scan_at):
    age = None if scan_at is None else round(max(0.0, now - scan_at), 2)
    return json.dumps({"t": int(wall), "scan_age": age}, separators=(",", ":"))
