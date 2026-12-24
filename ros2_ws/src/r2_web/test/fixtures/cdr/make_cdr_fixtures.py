# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The reference for www/cdr.js: what foxglove_bridge sends (the CDR bytes and their schema) and
what rosbridge sent for the same message (the JSON the pages are written against).

Run on a Pi with ROS loaded, never in the tests (they only read the JSON files it writes):
    python3 make_cdr_fixtures.py --out DIR      write msg__*.json and srv__*.json in DIR
    python3 make_cdr_fixtures.py --check DIR    capture again and compare with DIR (another distro)
It uses its own ROS domain (77, localhost only) and its own two bridges (127.0.0.1:8766
foxglove_bridge, 127.0.0.1:9096 rosbridge), so the running r2d2 service never sees it."""
import argparse
import asyncio
import base64
import json
import math
import os
import signal
import struct
import subprocess
import sys
import threading
import time

os.environ["ROS_DOMAIN_ID"] = "77"
os.environ["ROS_AUTOMATIC_DISCOVERY_RANGE"] = "LOCALHOST"

import rclpy  # noqa: E402
from rclpy.executors import MultiThreadedExecutor  # noqa: E402
from rclpy.node import Node  # noqa: E402
from rclpy.serialization import serialize_message  # noqa: E402
from tornado.httpclient import HTTPRequest  # noqa: E402
from tornado.websocket import websocket_connect  # noqa: E402

from builtin_interfaces.msg import Time  # noqa: E402
from geometry_msgs.msg import PoseStamped  # noqa: E402
from nav_msgs.msg import OccupancyGrid, Odometry  # noqa: E402
from rcl_interfaces.msg import Parameter, ParameterValue, SetParametersResult  # noqa: E402
from rcl_interfaces.srv import GetParameters, SetParameters  # noqa: E402
from rosapi_msgs.srv import Nodes  # noqa: E402
from sensor_msgs.msg import CameraInfo, CompressedImage, Imu, LaserScan  # noqa: E402
from std_msgs.msg import Bool, Empty, Float32, Header, Int16, String  # noqa: E402
from std_srvs.srv import Trigger  # noqa: E402
from vision_msgs.msg import Detection2D, Detection2DArray, ObjectHypothesisWithPose  # noqa: E402

FOX_PORT, ROS_PORT = 8766, 9096
STAMP = Time(sec=1798120000, nanosec=123456789)


def header(frame="base_link"):
    return Header(stamp=STAMP, frame_id=frame)


def samples():
    """type name -> (class, message): one of each type the pages subscribe to or publish."""
    odom = Odometry(header=header("odom"), child_frame_id="base_link")
    odom.pose.pose.position.x, odom.pose.pose.position.y = 1.25, -0.5
    odom.pose.pose.orientation.z, odom.pose.pose.orientation.w = 0.38268343, 0.92387953
    odom.pose.covariance = [float(i) for i in range(36)]
    odom.pose.covariance[7] = math.nan
    odom.twist.twist.linear.x, odom.twist.twist.angular.z = 0.3, -0.75
    grid = OccupancyGrid(header=header("map"))
    grid.info.map_load_time = STAMP
    grid.info.resolution, grid.info.width, grid.info.height = 0.05, 10, 5
    grid.info.origin.position.x = -2.5
    grid.data = [(-1, 0, 100)[i % 3] for i in range(50)]
    scan = LaserScan(header=header("laser"), angle_min=-3.14159, angle_max=3.14159, angle_increment=0.0175,
                     time_increment=0.0001, scan_time=0.1, range_min=0.05, range_max=12.0)
    scan.ranges = [0.5, math.inf, math.nan, 1.75, 12.0, -math.inf]
    scan.intensities = [47.0, 0.0, 0.0, 10.0, 1.0, 0.0]
    imu = Imu(header=header("imu"))
    imu.orientation.x, imu.orientation.w = 0.1, 0.995
    imu.orientation_covariance = [0.01, 0, 0, 0, 0.01, 0, 0, 0, 0.01]
    imu.angular_velocity.z, imu.linear_acceleration.z = 0.02, 9.81
    imu.angular_velocity_covariance[0] = -1.0
    info = CameraInfo(header=header("cam1"), height=480, width=640, distortion_model="plumb_bob",
                      binning_x=0, binning_y=0)
    info.d = [0.1, -0.2, 0.001, 0.002, 0.0]
    info.k = [500.0, 0.0, 320.0, 0.0, 500.0, 240.0, 0.0, 0.0, 1.0]
    info.r = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]
    info.p = [500.0, 0.0, 320.0, 0.0, 0.0, 500.0, 240.0, 0.0, 0.0, 0.0, 1.0, 0.0]
    info.roi.x_offset, info.roi.width = 4, 100
    img = CompressedImage(header=header("cam1"), format="jpeg", data=bytes(i % 256 for i in range(300)))
    dets = Detection2DArray(header=header("cam1"))
    for i, (cx, cy) in enumerate(((100.5, 80.0), (300.0, 200.25))):
        d = Detection2D(header=header("cam1"), id=f"face{i}")
        d.bbox.center.position.x, d.bbox.center.position.y, d.bbox.center.theta = cx, cy, 0.0
        d.bbox.size_x, d.bbox.size_y = 40.0, 52.0
        h = ObjectHypothesisWithPose()
        h.hypothesis.class_id, h.hypothesis.score = "face", 0.875
        d.results = [h]
        dets.detections.append(d)
    pose = PoseStamped(header=header("map"))
    pose.pose.position.x, pose.pose.position.y, pose.pose.orientation.w = 2.0, 1.0, 1.0
    return {
        "std_msgs/msg/Bool": (Bool, Bool(data=True)),
        "std_msgs/msg/Empty": (Empty, Empty()),
        "std_msgs/msg/Float32": (Float32, Float32(data=-12.5)),
        "std_msgs/msg/Int16": (Int16, Int16(data=-300)),
        "std_msgs/msg/String": (String, String(data='{"mode": "patrol", "ñ": "R2 \\"D2\\""}')),
        "nav_msgs/msg/Odometry": (Odometry, odom),
        "nav_msgs/msg/OccupancyGrid": (OccupancyGrid, grid),
        "sensor_msgs/msg/LaserScan": (LaserScan, scan),
        "sensor_msgs/msg/Imu": (Imu, imu),
        "sensor_msgs/msg/CameraInfo": (CameraInfo, info),
        "sensor_msgs/msg/CompressedImage": (CompressedImage, img),
        "vision_msgs/msg/Detection2DArray": (Detection2DArray, dets),
        "geometry_msgs/msg/PoseStamped": (PoseStamped, pose),
    }


def service_cases():
    """service type -> (class, server name, [(request, request as rosbridge JSON args)])."""
    def pv(**kw):
        return ParameterValue(**kw)
    set_req = SetParameters.Request(parameters=[
        Parameter(name="rotate", value=pv(type=2, integer_value=180)),
        Parameter(name="yaw_deg", value=pv(type=3, double_value=-12.5)),
        Parameter(name="pixelate", value=pv(type=1, bool_value=True)),
        Parameter(name="box", value=pv(type=4, string_value="standing")),
    ])
    set_args = {"parameters": [
        {"name": "rotate", "value": {"type": 2, "integer_value": 180}},
        {"name": "yaw_deg", "value": {"type": 3, "double_value": -12.5}},
        {"name": "pixelate", "value": {"type": 1, "bool_value": True}},
        {"name": "box", "value": {"type": 4, "string_value": "standing"}},
    ]}
    return {
        "rcl_interfaces/srv/SetParameters": (SetParameters, "/fx/set_parameters", [(set_req, set_args)]),
        "rcl_interfaces/srv/GetParameters": (GetParameters, "/fx/get_parameters",
                                             [(GetParameters.Request(names=["cameras", "hfov_deg"]),
                                               {"names": ["cameras", "hfov_deg"]})]),
        "std_srvs/srv/Trigger": (Trigger, "/fx/trigger", [(Trigger.Request(), {})]),
        "rosapi_msgs/srv/Nodes": (Nodes, "/fx/nodes", [(Nodes.Request(), {})]),
    }


def topic_of(type_name):
    pkg, _, name = type_name.split("/")
    return f"/fx/{pkg}_{name}"


class Samples(Node):
    def __init__(self):
        super().__init__("cdr_fixtures")
        self.pubs = [(self.create_publisher(cls, topic_of(t), 1), msg) for t, (cls, msg) in samples().items()]
        self.create_timer(0.25, lambda: [p.publish(m) for p, m in self.pubs])

        def set_params(req, res):
            res.results = [SetParametersResult(successful=(i % 2 == 0), reason="" if i % 2 == 0 else "out of range")
                           for i, _ in enumerate(req.parameters)]
            return res

        def get_params(req, res):
            res.values = [ParameterValue(type=4, string_value="cam1,cam2"), ParameterValue(type=3, double_value=62.2)]
            return res

        def trigger(_req, res):
            res.success, res.message = True, "ok ñ"
            return res

        def nodes(_req, res):
            res.nodes = ["/fake_lidar", "/sim_world"]
            return res

        for _, (cls, name, _) in service_cases().items():
            fn = {"/fx/set_parameters": set_params, "/fx/get_parameters": get_params,
                  "/fx/trigger": trigger, "/fx/nodes": nodes}[name]
            self.create_service(cls, name, fn)


def finite(v):
    """rosbridge sends inf/nan of a float32[] as null but of a float64[N] as a bare NaN, which is not
    JSON: a browser's JSON.parse throws and the page loses that message. The pages can only ever have
    seen null, so the reference has null for every non-finite number."""
    if isinstance(v, float) and not math.isfinite(v):
        return None
    if isinstance(v, list):
        return [finite(x) for x in v]
    if isinstance(v, dict):
        return {k: finite(x) for k, x in v.items()}
    return v


def b64(data):
    return base64.b64encode(bytes(data)).decode()


async def read_until(ws, done, secs, on):
    end = time.monotonic() + secs
    while time.monotonic() < end and not done():
        try:
            m = await asyncio.wait_for(ws.read_message(), 0.5)
        except asyncio.TimeoutError:
            continue
        if m is None:
            raise RuntimeError("bridge closed the socket")
        on(m)


async def from_foxglove(types, services):
    req = HTTPRequest(f"ws://127.0.0.1:{FOX_PORT}/", headers={"Sec-WebSocket-Protocol": "foxglove.sdk.v1"})
    ws = await websocket_connect(req, subprotocols=["foxglove.sdk.v1"])
    chans, srvs, got, resp = {}, {}, {}, {}
    sub_topic = {}

    def on(m):
        if isinstance(m, str):
            j = json.loads(m)
            if j["op"] == "advertise":
                for c in j["channels"]:
                    chans[c["topic"]] = c
            elif j["op"] == "advertiseServices":
                for s in j["services"]:
                    srvs[s["name"]] = s
            elif j["op"] == "serviceCallFailure":
                raise RuntimeError(f"foxglove service call failed: {m}")
        elif m[0] == 1:
            sid = struct.unpack_from("<I", m, 1)[0]
            got.setdefault(sub_topic[sid], m[13:])
        elif m[0] == 3:
            _sid, cid, elen = struct.unpack_from("<III", m, 1)
            resp[cid] = m[13 + elen:]

    wanted = {topic_of(t) for t in types}
    await read_until(ws, lambda: wanted <= set(chans) and {n for _, n, _ in services.values()} <= set(srvs), 15, on)
    subs = []
    for i, t in enumerate(sorted(wanted)):
        sub_topic[i] = t
        subs.append({"id": i, "channelId": chans[t]["id"]})
    ws.write_message(json.dumps({"op": "subscribe", "subscriptions": subs}))
    await read_until(ws, lambda: wanted <= set(got), 15, on)
    calls = {}
    for n, (stype, (_cls, name, cases)) in enumerate(services.items()):
        for k, (request, _args) in enumerate(cases):
            cid = 100 * n + k
            calls[cid] = (stype, k)
            payload = serialize_message(request)
            ws.write_message(struct.pack("<BIII", 2, srvs[name]["id"], cid, 3) + b"cdr" + payload, binary=True)
    await read_until(ws, lambda: set(calls) <= set(resp), 15, on)
    ws.close()
    return chans, srvs, got, {calls[c]: r for c, r in resp.items()}


async def from_rosbridge(types, services):
    ws = await websocket_connect(f"ws://127.0.0.1:{ROS_PORT}/")
    got, resp = {}, {}

    def on(m):
        j = json.loads(m)
        if j.get("op") == "publish":
            got.setdefault(j["topic"], j["msg"])
        elif j.get("op") == "service_response":
            if not j.get("result"):
                raise RuntimeError(f"rosbridge service call failed: {m}")
            resp[j["id"]] = j["values"]

    for t in types:
        ws.write_message(json.dumps({"op": "subscribe", "topic": topic_of(t), "type": t}))
    wanted = {topic_of(t) for t in types}
    await read_until(ws, lambda: wanted <= set(got), 15, on)
    ids = {}
    for stype, (_cls, name, cases) in services.items():
        for k, (_req, args) in enumerate(cases):
            ids[f"{name}#{k}"] = (stype, k)
            ws.write_message(json.dumps({"op": "call_service", "id": f"{name}#{k}", "service": name,
                                         "type": stype, "args": args}))
    await read_until(ws, lambda: set(ids) <= set(resp), 15, on)
    ws.close()
    return got, {ids[i]: v for i, v in resp.items()}


def fixtures():
    types, services = samples(), service_cases()
    fox_chans, fox_srvs, fox_msgs, fox_resp = asyncio.run(from_foxglove(types, services))
    ros_msgs, ros_resp = asyncio.run(from_rosbridge(types, services))
    out = {}
    for t in types:
        c = fox_chans[topic_of(t)]
        if c["encoding"] != "cdr" or c.get("schemaEncoding") != "ros2msg":
            raise RuntimeError(f"{t}: unexpected encoding {c['encoding']}/{c.get('schemaEncoding')}")
        pkg, _, name = t.split("/")
        out[f"msg__{pkg}__{name}.json"] = {"type": t, "schemaName": c["schemaName"], "schema": c["schema"],
                                           "schemaEncoding": c["schemaEncoding"], "cdr_b64": b64(fox_msgs[topic_of(t)]),
                                           "rosbridge": finite(ros_msgs[topic_of(t)])}
    for stype, (_cls, name, cases) in services.items():
        s = fox_srvs[name]
        pkg, _, sname = stype.split("/")
        out[f"srv__{pkg}__{sname}.json"] = {
            "type": stype,
            "request": {k: s["request"].get(k) for k in ("encoding", "schemaName", "schemaEncoding", "schema")},
            "response": {k: s["response"].get(k) for k in ("encoding", "schemaName", "schemaEncoding", "schema")},
            "cases": [{"request_json": args, "request_cdr_b64": b64(serialize_message(req)),
                       "response_cdr_b64": b64(fox_resp[(stype, k)]), "response_json": finite(ros_resp[(stype, k)])}
                      for k, (req, args) in enumerate(cases)],
        }
    return out


def start_bridges():
    env = dict(os.environ)
    fox = subprocess.Popen(["ros2", "run", "foxglove_bridge", "foxglove_bridge", "--ros-args",
                            "-p", f"port:={FOX_PORT}", "-p", "address:=127.0.0.1", "-p", "sysinfo:=false",
                            "-p", "capabilities:=[clientPublish,services]"],
                           env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    ros = subprocess.Popen(["ros2", "run", "rosbridge_server", "rosbridge_websocket", "--ros-args",
                            "-p", f"port:={ROS_PORT}", "-p", "address:=127.0.0.1"],
                           env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return [fox, ros]


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--out")
    g.add_argument("--check")
    a = ap.parse_args()
    rclpy.init()
    node = Samples()
    ex = MultiThreadedExecutor()
    ex.add_node(node)
    threading.Thread(target=ex.spin, daemon=True).start()
    procs = start_bridges()
    try:
        time.sleep(8)   # both bridges up and the samples discovered
        out = fixtures()
    finally:
        for p in procs:
            os.killpg(p.pid, signal.SIGINT)
        for p in procs:
            try:
                p.wait(5)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)
        ex.shutdown()
        rclpy.try_shutdown()
    if a.out:
        os.makedirs(a.out, exist_ok=True)
        for name, data in out.items():
            with open(os.path.join(a.out, name), "w", encoding="utf-8") as f:
                json.dump(data, f, indent=1, ensure_ascii=False, sort_keys=True, allow_nan=False)
                f.write("\n")
        print(f"{len(out)} fixtures in {a.out}")
        return 0
    bad = 0
    for name, data in out.items():
        with open(os.path.join(a.check, name), encoding="utf-8") as f:
            ref = json.load(f)
        for k in ("schema", "cdr_b64", "rosbridge", "cases"):
            if ref.get(k) != data.get(k) and not (k == "rosbridge" and json.dumps(ref.get(k)) == json.dumps(data.get(k))):
                print(f"DIFFERENT {name}: {k}")
                bad += 1
    print("same as the fixtures" if not bad else f"{bad} differences")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
