# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""rosbridge's allow list: the topics the pages publish and read and the services they call, and
nothing else. web.launch.py passes it to rosbridge_websocket and rosapi as their *_glob parameters
(read-only: fixed at start). test/test_rosbridge_allow.py fails if a page uses a name not here.

Needs rosbridge >= 2.7.0 (Jazzy apt: 2.7.1) or >= 4.2.0 (Lyrical apt: 4.2.1): older ones have no
topics_pub_glob/topics_sub_glob, would ignore them and leave everything open, so the launch does
not start them (supported()). topics_glob is never passed: rosbridge would join it to the others.
No rclpy and no launch here, so it can be tested anywhere."""
import re

PUBLISH = (
    "/r2/track_mode", "/dome/angle_reset", "/pico/command", "/pico/mirror_request", "/pico/telemetry_request",
    "/marker/preview", "/marker/pick", "/nav/goal", "/nav/cancel", "/sim/world_cmd", "/pad/foot", "/pad/dome", "/pad/xbox",
)
SUBSCRIBE = (
    "/dome/speed_cmd", "/r2/track_mode", "/r2/mode", "/r2/run", "/r2/auto_mode", "/r2/modes/reload",
    "/mega/tx", "/mega/log", "/mega/connected", "/mega/pads", "/pico/state", "/pico/mirror", "/dome/angle_estimate",
    "/cameras/*/faces", "/cameras/*/camera_info", "/ranges", "/imu/data", "/imu/status", "/imu/tilt", "/marker/mask/compressed",
    "/marker/pick_result", "/come/state", "/follow/state", "/come/preview", "/gestures/state", "/odom", "/scan", "/scan_raw",
    "/wander/state", "/explore/state", "/nav/state", "/sim/world", "/sim/sensors", "/lidar/info", "/web/heartbeat",
)
SERVICES = (
    "/r2/auto_mode/disable", "/r2/track_mode/disable", "/imu/level_here", "/imu/heading_zero",
    "/imu/forget_calibration", "/imu/set_parameters", "/dome_tracker/get_parameters",
    "/dome_tracker/set_parameters", "/cameras/*/face_detector/get_parameters",
    "/cameras/*/face_detector/set_parameters", "/cameras/*/camera/set_parameters", "/navigator/set_parameters",
    "/wander/set_parameters", "/explore/set_parameters", "/rosapi/nodes", "/lidar/auto_align",
)
# foxglove_bridge publishes what a page sends as VOLATILE (and the first message after an advertise
# was lost), so with web_bridge:=foxglove a page POSTs these to /api/latched and web_console
# publishes them TRANSIENT_LOCAL (test/test_bridge_api.py: exactly the topics the pages latch).
LATCHED = {"/r2/track_mode": "std_msgs/msg/Bool", "/nav/route": "std_msgs/msg/String"}

# patterns that match nothing: an empty list would not stop advertising actions in rosbridge 2.7.1
NO_PARAMS = ("/r2_web/no_params",)
NO_ACTIONS = ("/r2_web/no_actions",)

# Named extension points, filled by the map and Nav2 work (plan 03). Each key is a capability of
# r2_sensors.hardware.capabilities(), except those in ALWAYS, which have no condition: the map works
# on the Pi 4 too. Nav2 names are only allowed with the nav2 capability.
EXTENSIONS = {
    # Live and Setup -> Motion's map (navdata.js, tab_motion.js): slam_toolbox's map, map_nav's state, Save as, the route and where R2 is
    "map": {"publish": ("/map_nav/cmd", "/nav/route", "/locate/cmd"), "subscribe": ("/map", "/map_nav/state", "/locate/state"), "services": ()},
    "nav2": {"publish": (), "subscribe": (), "services": ()},
}
ALWAYS = ("map",)


def allowed(enabled=()):
    on = [k for k in EXTENSIONS if k in ALWAYS or k in set(enabled)]
    return {
        "publish": PUBLISH + tuple(p for k in on for p in EXTENSIONS[k]["publish"]),
        "subscribe": SUBSCRIBE + tuple(p for k in on for p in EXTENSIONS[k]["subscribe"]),
        "services": SERVICES + tuple(p for k in on for p in EXTENSIONS[k]["services"]),
    }


def glob_string(patterns):
    """rosbridge's list format: "[/a, /b]", no quotes inside, sorted and without repeats."""
    return "[" + ", ".join(sorted(set(patterns))) + "]"


def version_of(package_xml):
    m = re.search(r"<version>\s*(\d+)\.(\d+)\.(\d+)\s*</version>", package_xml)
    if not m:
        raise ValueError("no <version> in package.xml")
    return tuple(int(x) for x in m.groups())


def supported(version):
    """The versions with topics_pub_glob/topics_sub_glob (Kilted's 3.x is not used nor checked)."""
    return (2, 7, 0) <= tuple(version) < (3, 0, 0) or tuple(version) >= (4, 2, 0)


def launch_arguments(enabled=()):
    a = allowed(enabled)
    return {
        "topics_pub_glob": glob_string(a["publish"]),
        "topics_sub_glob": glob_string(a["subscribe"]),
        "services_glob": glob_string(a["services"]),
        "params_glob": glob_string(NO_PARAMS),
        "actions_glob": glob_string(NO_ACTIONS),
    }


def glob_to_regex(pattern):
    """rosbridge's glob (`*` = one name part) as one of foxglove_bridge's regexes, whole name only."""
    return "^" + "[^/]+".join(re.escape(part) for part in pattern.split("*")) + "$"


def foxglove_parameters(enabled=()):
    """foxglove_bridge's parameters for web_bridge:=foxglove: the same allow list as rosbridge's,
    the latched topics through web_console (POST /api/latched), no rosapi (web_console answers
    /api/nodes), no parameters and nothing of Foxglove's own (cloud, assets, graph), inside the Pi only."""
    a = allowed(enabled)
    publish = [t for t in a["publish"] if t not in LATCHED]
    rx = lambda names: sorted({glob_to_regex(n) for n in names})
    return {
        "topic_whitelist": rx(a["subscribe"]),
        "client_topic_whitelist": rx(publish),
        "service_whitelist": rx(s for s in a["services"] if s != "/rosapi/nodes"),
        "param_whitelist": ["(?!)"],          # matches nothing (an empty list does not pass as a string array)
        "capabilities": ["clientPublish", "services"],
        "address": "127.0.0.1",
        "sysinfo": False,
        "include_hidden": False,
    }


def node_parameters(enabled=()):
    """(rosbridge_websocket, rosapi): rosapi does not declare actions_glob."""
    ws = launch_arguments(enabled)
    rosapi = {k: v for k, v in ws.items() if k != "actions_glob"}
    return ws, rosapi
