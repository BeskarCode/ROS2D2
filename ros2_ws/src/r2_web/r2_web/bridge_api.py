# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""GET /api/bridge (which bridge the pages talk to: web_bridge:= of the launch) and GET /api/nodes
(the running nodes, what /rosapi/nodes gave; with foxglove_bridge rosapi does not run).
POST /api/latched (with foxglove_bridge: a value the page wants latched, which web_console publishes
TRANSIENT_LOCAL; the bridge would publish it VOLATILE and lose the first one after an advertise).
No rclpy here, so it can be tested anywhere."""

from r2_web.rosbridge_allow import LATCHED

KINDS = {"std_msgs/msg/Bool": bool, "std_msgs/msg/String": str}

BRIDGES = ("rosbridge", "foxglove")


def bridge_payload(kind):
    return {"bridge": kind if kind in BRIDGES else "rosbridge"}


def latched_message(body):
    """(code, answer, (topic, data) or None) for a POST /api/latched body {"topic", "msg": {"data"}}."""
    if not isinstance(body, dict) or body.get("topic") not in LATCHED:
        return 400, {"error": "not a latched topic of the console"}, None
    msg = body.get("msg")
    kind = KINDS[LATCHED[body["topic"]]]
    if not isinstance(msg, dict) or type(msg.get("data")) is not kind:
        return 400, {"error": f"{body['topic']} needs {{\"data\": {kind.__name__}}}"}, None
    return 200, {"ok": True}, (body["topic"], msg["data"])


def node_names(pairs):
    """[(name, namespace)] from get_node_names_and_namespaces() -> {"nodes": ["/ns/name", ...]}."""
    full = {(ns.rstrip("/") + "/" + name) if ns not in ("", "/") else "/" + name for name, ns in pairs}
    return {"nodes": sorted(full)}
