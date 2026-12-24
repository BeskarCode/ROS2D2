# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""GET /api/bridge (which bridge the pages talk to: web_bridge:= of the launch) and GET /api/nodes
(the running nodes, what /rosapi/nodes gave; with foxglove_bridge rosapi does not run).
No rclpy here, so it can be tested anywhere."""

BRIDGES = ("rosbridge", "foxglove")


def bridge_payload(kind):
    return {"bridge": kind if kind in BRIDGES else "rosbridge"}


def node_names(pairs):
    """[(name, namespace)] from get_node_names_and_namespaces() -> {"nodes": ["/ns/name", ...]}."""
    full = {(ns.rstrip("/") + "/" + name) if ns not in ("", "/") else "/" + name for name, ns in pairs}
    return {"nodes": sorted(full)}
