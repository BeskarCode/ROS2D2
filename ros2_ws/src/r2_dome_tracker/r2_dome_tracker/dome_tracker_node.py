# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""R2 dome tracker node: turns the dome to look at the closest face.

One or more cameras, as listed in r2_camera's cameras.yaml. Each has a direction
(<camera>.yaw_deg, from the dome's front, + = right) and a field of view (<camera>.hfov_deg),
so a face anywhere in any picture becomes an angle from the dome's front; the dome turns
towards the biggest face seen by any camera.

Topics:
  in   /cameras/<camera>/faces         vision_msgs/Detection2DArray  (biggest face first)
  in   /cameras/<camera>/camera_info   sensor_msgs/CameraInfo        (picture width)
  out  /dome/speed_cmd                 std_msgs/Int16   ShadowMD DM: units, ~15 per second
                                                        while enabled; the Mega bridge turns
                                                        it into DM:<speed>
  in   /r2/track_mode                  std_msgs/Bool    face tracking, PS + L2 on the dome Nav (latched);
                                                        off = the dome is left alone. Independent of
                                                        the autonomous mode of the feet
  in   /r2/mode                        std_msgs/String  which mode is on (latched); while one is, this node
                                                        publishes nothing (the mode moves the dome)
  out  ~/status                        std_msgs/String  disabled | mode | track off | no face | waiting | tracking
  out  /mega/command                   std_msgs/String  sound_new_face (a MarcDuino sound) when it picks a face
                                                        to follow, with face tracking on

With several faces it follows one, calmly (FaceLock): the first one while it stays near where it was,
even if a bigger one comes in; lost, it waits lock_calm_s with the dome still, then picks the biggest
face in view and plays sound_new_face (at most every sound_min_gap_s).
  out  /dome/angle_estimate            std_msgs/Float32 degrees, + = right; worked out from the speeds
                                                        sent, as the dome has no position sensor
  in   /dome/angle_reset               std_msgs/Empty   "the dome is facing front now": angle = 0

simulate:=true closes the loop without a Mega: the faces are shifted as if the cameras
had turned with the estimated dome angle, so the (virtual) dome stops when it faces you.

All gains can be changed while running (ros2 param set, or the web console).
"""

import os

import rclpy
from ament_index_python.packages import get_package_share_directory
from rcl_interfaces.msg import ParameterDescriptor, SetParametersResult
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy
from rclpy.time import Time
from sensor_msgs.msg import CameraInfo
from std_msgs.msg import Bool, Empty, Float32, Int16, String
from vision_msgs.msg import Detection2DArray

from r2_camera.config import config_path, load_cameras
from r2_dome_tracker.control import (DomeTracker, FaceLock, Gains, SoundGate, SpeedIntegrator, bearing_deg,
                                     face_error, face_to_error, status_due)

GAIN_PARAMS = {"min_speed", "max_speed", "kd", "deadzone", "invert", "lost_after"}


def cameras_from_config(path):
    """{name: (yaw_deg, hfov_deg)} for every camera in r2_camera's cameras.yaml (or found, on auto)."""
    cams = load_cameras(config_path(path))
    return {name: (float(c["yaw_deg"]), float(c["hfov_deg"])) for name, c in cams.items()}


class DomeTrackerNode(Node):
    def __init__(self):
        super().__init__("dome_tracker")
        g = Gains()
        p = self.declare_parameter
        p("cameras_config", os.path.join(get_package_share_directory("r2_camera"), "config", "cameras.yaml"),
          ParameterDescriptor(description="cameras.yaml: the cameras, their direction and field of view"))
        p("enabled", True)
        p("rate_hz", 15.0, ParameterDescriptor(
            description="How often the speed is sent; the Mega stops the dome after 300 ms without one"))
        p("min_speed", g.min_speed, ParameterDescriptor(description="Speed just outside the dead zone"))
        p("max_speed", g.max_speed, ParameterDescriptor(description="Speed with the face at the edge"))
        p("kd", g.kd, ParameterDescriptor(
            description="How much the face's own speed counts, seconds: higher = catches up and brakes sooner"))
        p("deadzone", g.deadzone, ParameterDescriptor(description="Centre band with no movement, 0-1"))
        p("invert", g.invert, ParameterDescriptor(description="Turn the other way"))
        p("lost_after", g.lost_after, ParameterDescriptor(description="No face for this long: stop, seconds"))
        p("deg_per_s_at_80", 90.0, ParameterDescriptor(
            description="How fast the dome turns at speed 80, for the angle estimate: 360 / seconds per turn"))
        p("lock_gate_deg", 15.0, ParameterDescriptor(
            description="The face it follows is the one within this many degrees of where it last was"))
        p("lock_calm_s", 2.0, ParameterDescriptor(
            description="Its face lost: wait this long, dome still, before picking another"))
        p("sound_new_face", "S1:$12", ParameterDescriptor(
            description='MarcDuino command played when it picks a face to follow ("" = silent)'))
        p("sound_min_gap_s", 3.0, ParameterDescriptor(description="Not that sound again within this long"))
        p("simulate", False, ParameterDescriptor(
            description="No Mega: shift the faces by the estimated dome angle so the loop closes"))

        # One or more cameras: names from cameras.yaml; their aim and field of view become
        # parameters, so the web console can fix them live (or swap left and right)
        config = cameras_from_config(self.param("cameras_config"))
        p("cameras", list(config), ParameterDescriptor(description="Cameras whose faces the dome follows"))
        self.cams = list(self.param("cameras"))
        for name in self.cams:
            yaw, hfov = config.get(name, (0.0, 60.0))
            p(f"{name}.yaw_deg", yaw,
              ParameterDescriptor(description="Where it points: degrees from the dome's front, + = right"))
            p(f"{name}.hfov_deg", hfov, ParameterDescriptor(description="Horizontal field of view, degrees"))

        self.tracker = DomeTracker(self._gains())
        self.dome = SpeedIntegrator(self.param("deg_per_s_at_80"))   # every /dome/speed_cmd, whoever sends it
        self.width = {}            # picture width of each camera
        self.latest = {}           # each camera's newest picture: [(t, bearing_deg, size), ...]
        self.lock = FaceLock(self.param("lock_gate_deg"), self.param("lock_calm_s"))
        self.sound_gate = SoundGate(self.param("sound_min_gap_s"))
        self.waiting = False
        self._was_enabled = False
        self._status = (None, 0.0)   # (text, when) of the last status sent

        sensor_qos = QoSProfile(reliability=ReliabilityPolicy.BEST_EFFORT,
                                history=HistoryPolicy.KEEP_LAST, depth=1)
        for cam in self.cams:
            self.create_subscription(Detection2DArray, f"/cameras/{cam}/faces",
                                     lambda msg, cam=cam: self._on_faces(cam, msg), 10)
            self.create_subscription(CameraInfo, f"/cameras/{cam}/camera_info",
                                     lambda msg, cam=cam: self.width.__setitem__(cam, msg.width), sensor_qos)
        # The dome follows faces only with face tracking on (switched on from the dome Nav).
        # Latched by the Mega bridge; until it says otherwise it counts as off.
        self.track_on = False
        latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL,
                             reliability=ReliabilityPolicy.RELIABLE)
        self.create_subscription(Bool, "/r2/track_mode", self._on_track_mode, latched)
        self.mode = ""             # /r2/mode: "" = none; any mode (follow...) owns the dome
        self.create_subscription(String, "/r2/mode", self._on_mode, latched)
        self.pub_speed = self.create_publisher(Int16, "/dome/speed_cmd", 10)
        self.pub_status = self.create_publisher(String, "~/status", 10)
        self.pub_command = self.create_publisher(String, "/mega/command", 10)
        self.pub_angle = self.create_publisher(Float32, "/dome/angle_estimate", 10)
        self.create_subscription(Empty, "/dome/angle_reset", lambda _: self.dome.reset(), 10)
        # the angle counts every speed ordered: ours, and Follow a colour's or the wander node's while a mode is on
        self.create_subscription(Int16, "/dome/speed_cmd", self._on_speed_cmd, 10)

        self.add_on_set_parameters_callback(self._check_params)
        self.add_post_set_parameters_callback(self._after_params)
        self._timer = self.create_timer(1.0 / self.get_parameter("rate_hz").value, self._tick)
        self.get_logger().info("following faces from " + ", ".join(
            f"{c} ({self.param(c + '.yaw_deg'):+.0f} deg)" for c in self.cams))

    def param(self, name):
        return self.get_parameter(name).value

    def _gains(self):
        return Gains(min_speed=self.param("min_speed"), max_speed=self.param("max_speed"),
                     kd=self.param("kd"), deadzone=self.param("deadzone"),
                     invert=self.param("invert"), lost_after=self.param("lost_after"))

    def _check_params(self, params):
        new = {prm.name: prm.value for prm in params}
        lo = new.get("min_speed", self.param("min_speed"))
        hi = new.get("max_speed", self.param("max_speed"))
        if not 0 <= lo <= hi <= 127:
            return SetParametersResult(successful=False, reason="need 0 <= min_speed <= max_speed <= 127")
        if not 0 <= new.get("deadzone", 0) < 1:
            return SetParametersResult(successful=False, reason="deadzone must be 0-1")
        if new.get("deg_per_s_at_80", 1) <= 0:
            return SetParametersResult(successful=False, reason="need deg_per_s_at_80 > 0")
        if any(not 0 < v < 180 for k, v in new.items() if k.endswith(".hfov_deg")):
            return SetParametersResult(successful=False, reason="hfov_deg must be between 0 and 180")
        if new.get("rate_hz", 1) <= 0:
            return SetParametersResult(successful=False, reason="rate_hz must be > 0")
        if "cameras" in new or "cameras_config" in new:
            return SetParametersResult(successful=False, reason="the cameras are fixed at start; relaunch to change them")
        return SetParametersResult(successful=True)

    def _after_params(self, params):
        names = {prm.name for prm in params}
        if names & GAIN_PARAMS:
            self.tracker.gains = self._gains()
        if names & {"lock_gate_deg", "lock_calm_s"}:
            self.lock.gate_deg = self.param("lock_gate_deg")
            self.lock.calm_s = self.param("lock_calm_s")
        if "sound_min_gap_s" in names:
            self.sound_gate.min_gap_s = self.param("sound_min_gap_s")
        if "deg_per_s_at_80" in names:
            self.dome.est.deg_per_s_at_80 = self.param("deg_per_s_at_80")
        if "rate_hz" in names:
            self._timer.cancel()
            self._timer = self.create_timer(1.0 / self.param("rate_hz"), self._tick)

    def _cam_geometry(self):
        return [(self.param(c + ".yaw_deg"), self.param(c + ".hfov_deg")) for c in self.cams]

    def _active(self):
        """Following faces now: tracking on, enabled, and no mode owning the dome."""
        return self.track_on and not self.mode and self.param("enabled")

    def _send_status(self, text, now):
        """The console's tracker pill: when it changes, else once a second (not 15 a second)."""
        if status_due(text, now, *self._status):
            self.pub_status.publish(String(data=text))
            self._status = (text, now)

    def _on_faces(self, cam, msg):
        if not self._active():
            return          # nobody follows them now (the lock and speed are reset when it stops anyway)
        width = self.width.get(cam)
        if width is None:
            self.get_logger().warning(f"no camera_info from {cam} yet, waiting for the picture width",
                                   throttle_duration_sec=10.0)
            return
        t = Time.from_msg(msg.header.stamp).nanoseconds / 1e9   # when the picture was taken
        yaw, hfov = self.param(cam + ".yaw_deg"), self.param(cam + ".hfov_deg")
        self.latest[cam] = [(t, bearing_deg(face_error(d.bbox.center.position.x, width), yaw, hfov),
                             d.bbox.size_x / width) for d in msg.detections]

        # Every face seen recently by any camera; the lock follows one of them. Its bearing for the
        # lock is in a frame that does not turn with the dome (the cameras ride on it: add the
        # estimated dome angle; in simulation they stand still, the bearing already is that).
        now = self.get_clock().now().nanoseconds / 1e9
        simulate = self.param("simulate")
        faces = [(ft, b if simulate else b + self.dome_angle, size, b)
                 for got in self.latest.values() for ft, b, size in got
                 if now - ft <= self.param("lost_after")]
        best, new, self.waiting = self.lock.update(faces, now)
        if new and self.track_on and not self.mode and self.param("enabled"):
            sound = self.param("sound_new_face").strip()
            if sound and self.sound_gate.ready(now):
                self.pub_command.publish(String(data=sound))      # hello: a new face to follow
        err = None if best is None else face_to_error(best[3], self.dome_angle, self._cam_geometry(), simulate)
        if err is None:
            self.tracker.no_face()
        else:
            self.tracker.face(err, best[0])

    def _on_mode(self, msg):
        self.mode = msg.data

    def _on_track_mode(self, msg):
        self.track_on = msg.data

    def _now(self):
        return self.get_clock().now().nanoseconds / 1e9

    def _on_speed_cmd(self, msg):
        self.dome.on_speed(self._now(), msg.data, self.param("invert"))

    @property
    def dome_angle(self):
        return self.dome.angle(self._now())

    def on_exit(self):
        """run() calls it before destroying the node, while it can still publish: stop the dome."""
        self.pub_speed.publish(Int16(data=0))

    def _tick(self):
        self._step(self._now())
        self.pub_angle.publish(Float32(data=float(self.dome_angle)))

    def _step(self, now):
        """Publish this tick's speed and status; returns the speed the dome turns at."""
        if self.mode:
            # a mode is on: it drives the dome, this node stays silent (not even a zero)
            if self._was_enabled:
                self.tracker.reset()
                self.lock.reset()
            self._was_enabled = False
            self._send_status("mode", now)
            return 0
        if not self.param("enabled") or not self.track_on:
            if self._was_enabled:
                self.pub_speed.publish(Int16(data=0))   # one stop, then quiet: the controller is free
                self.tracker.reset()
                self.lock.reset()
            self._was_enabled = False
            self._send_status("disabled" if not self.param("enabled") else "track off", now)
            return 0
        self._was_enabled = True
        speed = self.tracker.speed(now)
        self.pub_speed.publish(Int16(data=speed))
        state = "tracking" if self.tracker.has_target(now) else "waiting" if self.waiting else "no face"
        self._send_status(state, now)
        return speed


def main():
    from r2_sensors.spin import run      # the EventsExecutor where this ROS has it
    run(DomeTrackerNode)


if __name__ == "__main__":
    main()
