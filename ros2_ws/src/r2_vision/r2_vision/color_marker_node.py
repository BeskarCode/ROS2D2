# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""R2 colour marker node: camera picture -> /marker, for the follow-a-colour mode.

Topics:
  in   /cameras/<follow.camera>/image_raw   sensor_msgs/Image  only while /r2/mode is follow (and
                                                              the camera cannot find the colour
                                                              itself) or the console is previewing
  in   /cameras/<follow.camera>/marker_raw  std_msgs/String    the blob the camera found itself
  in   /r2/mode                             std_msgs/String
  in   /r2/modes/reload                     std_msgs/Empty     modes.yaml was saved: read it again
  in   /marker/preview                      std_msgs/Bool      Setup -> Modes -> Follow is open
  in   /marker/pick                         std_msgs/String    {"x","y","hue_tol","light_tol"}
  out  /marker/pick_result                  std_msgs/String    {"h","s","v","rgb","warning","match","area"}
  out  /marker                              std_msgs/String    {"seen","bearing","area","cx","cy","t"}
  out  /marker/mask/compressed              sensor_msgs/CompressedImage  matches painted, preview only

A dome camera that searches itself (detect: camera) gets the colour (color_h ... color_ltol) and
detect=2 when follow starts, and finds the colour itself: no video goes over the WiFi. A camera
that does not know color_h (the ESP32-S3) only pauses its faces (detect=0) and the colour is
found here in its video, as before. Both get detect=1 back when follow ends. The commands go out
one at a time, in order (camera_commands.CameraCommander). If the camera's blob stops arriving
while following (the camera rebooted into faces, the WiFi dropped), the colour is followed in its
video again and the camera is asked to take the colour back.

Entering Come here puts the come camera (if it searches itself) on faces (detect=1) with
modes.yaml come.frontal_tol as its frontal_tol (in %), through the same commander, so a follow ->
come change reaches the cameras in order; saving modes.yaml during come sends frontal_tol again.
Entering Gestures puts the gestures camera (if it searches itself) on gestures (detect=3), and
leaving it puts it back on faces, in the same queue.
"""

import json
import os
import threading
import urllib.request

import cv2
import rclpy
from ament_index_python.packages import get_package_share_directory
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import CompressedImage, Image
from std_msgs.msg import Bool, Empty, String
from vision_msgs.msg import Detection2DArray

from r2_camera.config import config_path, load_cameras
from r2_nav.modes import load_modes, modes_path
from r2_vision.color_marker import ColorModel, Marker, find_marker, match_mask, shrink
from r2_vision.image_utils import image_to_bgr
from r2_vision.camera_commands import STALE_SEC, CameraCommander, marker_stale
from r2_vision.marker_logic import (GESTURES_RETRY_S, camera_jobs, frontal_pct, gestures_retry, marker_json, parse_pick,
                                    pick_result, preview_live, wants_video)
from r2_vision.remote_faces import control_url, faces_url

MASK_PERIOD = 0.2   # at most 5 mask pictures per second


class ColorMarkerNode(Node):
    def __init__(self):
        super().__init__("color_marker")
        self.declare_parameter("modes_config", "")
        self.declare_parameter("cameras_config", "")
        self.declare_parameter("jpeg_quality", 60)
        self._video_qos = QoSProfile(reliability=ReliabilityPolicy.BEST_EFFORT,
                                     history=HistoryPolicy.KEEP_LAST, depth=1)
        latched = QoSProfile(reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.TRANSIENT_LOCAL,
                             history=HistoryPolicy.KEEP_LAST, depth=1)
        self.mode = ""
        self.preview = False
        self._preview_at = None      # when the last /marker/preview true came
        self.follow = None           # the follow section of modes.yaml
        self.come = None             # the come section
        self.gestures = None         # the gestures section
        self._hands_sub = None       # gestures: its camera's hands, only to see that they keep coming
        self._last_hands = None      # when the last one came
        self._gestures_asked = 0.0   # when detect=3 was last asked for
        self.cameras = {}
        self.camera = None           # name of the camera we use
        self._sub = None
        self._sub_camera = None
        self._last = None            # last picture (BGR)
        self._prev = None            # last Marker, to keep the same blob
        self._last_mask = 0.0
        self._model = None
        self._color_on_camera = False   # the follow camera finds the colour itself
        self._marker_sub = None
        self._lock = threading.Lock()   # the commander's thread reports back here
        self._dirty = False             # it changed _color_on_camera: redo the subscriptions
        self._last_raw = None           # when the camera's blob last arrived
        self._commander = CameraCommander(self._tell, self._on_commander_result)
        self.pub_marker = self.create_publisher(String, "/marker", 10)
        self.pub_result = self.create_publisher(String, "/marker/pick_result", 10)
        self.pub_mask = self.create_publisher(CompressedImage, "/marker/mask/compressed", self._video_qos)
        self.create_subscription(String, "/r2/mode", self._on_mode, latched)
        self.create_subscription(Empty, "/r2/modes/reload", lambda _m: self._reload(), 10)
        self.create_subscription(Bool, "/marker/preview", self._on_preview, 10)
        self.create_subscription(String, "/marker/pick", self._on_pick, 10)
        self.create_timer(0.2, self._apply_dirty)
        self.create_timer(0.5, self._watchdog)
        self._reload()

    def _reload(self):
        """Read modes.yaml and cameras.yaml; on any problem log it and keep what we had."""
        try:
            path = self.get_parameter("modes_config").value
            if not path:
                path = modes_path(os.path.join(get_package_share_directory("r2_nav"), "config", "modes.yaml"))
            modes = load_modes(path)
            self.follow, self.come = modes["follow"], modes["come"]
            self.gestures = modes.get("gestures")
        except Exception as e:
            self.get_logger().error(f"modes.yaml: {e}")
        try:
            path = self.get_parameter("cameras_config").value
            if not path:
                path = config_path(os.path.join(get_package_share_directory("r2_camera"), "config", "cameras.yaml"))
            self.cameras = load_cameras(path)
        except Exception as e:
            self.get_logger().error(f"cameras.yaml: {e}")
        f = self.follow
        c = f["color"] if f else None
        self._model = ColorModel(c["h"], c["s"], c["v"], f["hue_tol"], f["light_tol"]) if c else None
        self._prev = None
        if self.mode == "follow" and self._color_on_camera and self._model is not None:
            # modes.yaml changed while following: the camera gets the new colour
            self._commander.follow(self.camera, self._model)
        if self.mode == "come" and self.come and self._on_camera(self.come["camera"]):
            self._commander.come(self.come["camera"], frontal_pct(self.come["frontal_tol"]))
        self._update_subscription()

    def _on_camera(self, name):
        """That camera searches itself (detect: camera): it takes /control commands."""
        return self.cameras.get(name, {}).get("detect") == "camera"

    def _cam_params(self):
        return self.cameras.get(self.camera, {})

    def _update_subscription(self):
        name = self.follow["camera"] if self.follow else None
        want = name is not None and wants_video(self.mode, self.preview, self._color_on_camera)
        want_marker = name is not None and self.mode == "follow" and self._color_on_camera
        if self._marker_sub is not None and not want_marker:
            self.destroy_subscription(self._marker_sub)
            self._marker_sub = None
        if want_marker and self._marker_sub is None:
            self._marker_sub = self.create_subscription(String, f"/cameras/{name}/marker_raw",
                                                        self._on_marker_raw, 10)
        if self._sub is not None and (not want or name != self._sub_camera):
            self.destroy_subscription(self._sub)
            self._sub = None
            self._sub_camera = None
        self.camera = name
        if want and self._sub is None:
            self._sub = self.create_subscription(Image, f"/cameras/{name}/image_raw", self._on_image,
                                                 self._video_qos)
            self._sub_camera = name
        if not want:
            self._last = None

    def _on_mode(self, msg):
        old, self.mode = self.mode, msg.data
        self._prev = None
        come = self.come or {}
        g_cam = (self.gestures or {}).get("camera")
        for job in camera_jobs(old, self.mode, self.camera, self._on_camera(self.camera), come.get("camera"),
                               self._on_camera(come.get("camera")), come.get("frontal_tol", 0.25),
                               g_cam, self._on_camera(g_cam)):
            if job[0] == "follow":
                self._commander.follow(self.camera, self._model)
            elif job[0] == "leave":
                with self._lock:
                    self._color_on_camera = False
                self._commander.leave(job[1])
            elif job[0] == "gestures":
                self._commander.gestures(job[1])
                self._gestures_asked = self.get_clock().now().nanoseconds / 1e9
            else:
                self._commander.come(job[1], job[2])
        self._update_subscription()
        self._watch_hands()

    def _watch_hands(self):
        """In gestures, listen to its camera's hands: if they stop (the camera rebooted into faces, or
        detect=3 was lost) the watchdog asks again."""
        cam = (self.gestures or {}).get("camera")
        want = self.mode == "gestures" and cam is not None and self._on_camera(cam)
        if self._hands_sub is not None and not want:
            self.destroy_subscription(self._hands_sub)
            self._hands_sub = None
        if want and self._hands_sub is None:
            self._last_hands = None
            self._hands_sub = self.create_subscription(
                Detection2DArray, f"/cameras/{cam}/hands",
                lambda _m: setattr(self, "_last_hands", self.get_clock().now().nanoseconds / 1e9), 10)

    def _apply_dirty(self):
        with self._lock:
            dirty, self._dirty = self._dirty, False
        if dirty:
            self._update_subscription()

    def _on_commander_result(self, camera, on_camera):
        """The commander's thread: the camera took the colour (it finds it itself) or not
        (ESP32-S3: the colour is found here in its video)."""
        if not on_camera:
            self.get_logger().warning(f"{camera} cannot find the colour itself: following it in its video")
        with self._lock:
            if self.mode == "follow" and camera == self.camera:
                self._color_on_camera = on_camera
                self._last_raw = self.get_clock().now().nanoseconds / 1e9
                self._dirty = True

    def _watchdog(self):
        """Following with the camera's blob, but none for a while: back to the video so R2 is
        not blind, and ask the camera to take the colour again. In gestures, no hands for a while:
        ask the camera for gestures again."""
        now = self.get_clock().now().nanoseconds / 1e9
        if self.preview and not preview_live(self._preview_at, now):
            self.get_logger().info("colour preview: the console stopped asking for it: camera video off")
            self.preview = False
            self._update_subscription()
        cam = (self.gestures or {}).get("camera")
        if gestures_retry(self.mode, cam is not None and self._on_camera(cam), self._last_hands, now,
                          self._gestures_asked, self._commander.idle()):
            self.get_logger().warning(f"no hands from {cam} for {GESTURES_RETRY_S:.0f} s: asking it for gestures again")
            self._gestures_asked = now
            self._commander.gestures(cam)
        with self._lock:
            stale = self.mode == "follow" and self._color_on_camera and marker_stale(self._last_raw, now)
            if stale:
                self._color_on_camera = False
        if not stale:
            return
        self.get_logger().warning(f"no colour from {self.camera} for {STALE_SEC:.0f} s: "
                                  "following it in its video and asking the camera again")
        self._update_subscription()
        if self._commander.idle() and self._model is not None:
            self._commander.follow(self.camera, self._model)

    def _on_preview(self, msg):
        self._preview_at = self.get_clock().now().nanoseconds / 1e9 if msg.data else None
        self.preview = bool(msg.data)
        self._update_subscription()

    def _tell(self, camera, var, val):
        """/control?var=...&val=... on the camera; True if it answered 200."""
        params = self.cameras.get(camera, {})
        url = control_url(params.get("faces_url") or faces_url(str(params.get("source", ""))), var, val)
        try:
            with urllib.request.urlopen(url, timeout=3.0) as r:
                r.read()
                return r.status == 200
        except Exception as e:   # the camera is off, or too old for this variable
            self.get_logger().warning(f"could not set {var}={val} on {camera} ({e})")
            return False

    def _on_marker_raw(self, msg):
        """The blob the camera found itself -> /marker, the same as from the video."""
        if self.mode != "follow":
            return
        try:
            d = json.loads(msg.data)
            marker = Marker(float(d["cx"]), float(d["cy"]), float(d["area"])) if d["seen"] else None
            age = float(d.get("lat_ms", 0.0)) / 1000.0
        except (ValueError, KeyError, TypeError):
            return
        now = self.get_clock().now().nanoseconds / 1e9
        with self._lock:
            self._last_raw = now
        hfov = float(self._cam_params().get("hfov_deg", 60.0))
        self.pub_marker.publish(String(data=marker_json(marker, hfov, now - age)))

    def _on_pick(self, msg):
        pick = parse_pick(msg.data)
        if pick is None:
            self.get_logger().warning("bad /marker/pick")
            return
        if self._last is None:
            self.get_logger().warning("/marker/pick: no picture yet (is /marker/preview on?)")
            return
        out = String()
        out.data = json.dumps(pick_result(self._last, *pick))
        self.pub_result.publish(out)

    def _on_image(self, msg):
        frame = image_to_bgr(msg)
        if frame is None or frame.ndim != 3:
            return
        self._last = frame                  # full size, for /marker/pick
        small = shrink(frame)               # the colour is searched at 320 px
        now = self.get_clock().now().nanoseconds / 1e9
        hfov = float(self._cam_params().get("hfov_deg", 60.0))
        marker = mask = None
        following_here = self.mode == "follow" and not self._color_on_camera
        if self._model is not None and (following_here or self.preview):
            mask = match_mask(small, self._model)       # once per picture, for the marker and the preview
            marker = find_marker(small, self._model, self._prev if following_here else None, mask=mask)
        if following_here:
            self._prev = marker
            out = String()
            out.data = marker_json(marker, hfov, now)
            self.pub_marker.publish(out)
        if self.preview and self._model is not None and now - self._last_mask >= MASK_PERIOD:
            self._last_mask = now
            self._publish_mask(small, mask, msg.header)

    def _publish_mask(self, frame, mask, header):
        img = frame.copy()
        img[mask > 0] = (255, 0, 255)
        ok, jpeg = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, self.get_parameter("jpeg_quality").value])
        if ok:
            out = CompressedImage()
            out.header = header
            out.format = "jpeg"
            out.data = jpeg.tobytes()
            self.pub_mask.publish(out)


def main():
    from r2_nav.spin import run      # the EventsExecutor where this ROS has it
    run(ColorMarkerNode)


if __name__ == "__main__":
    main()
