# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Odometry on the droid without wheel encoders (see odometry.py): what really went to the Mega
plus the IMU's heading. The simulator publishes its own /odom: this node runs only on the droid.

  in   /mega/tx    std_msgs/String     every line the Mega bridge wrote (ROS:FOOT:<drive>,<turn>)
  in   /imu/data   sensor_msgs/Imu     Madgwick orientation (r2_imu imu.launch.py), optional
  in   /odom_rf2o  nav_msgs/Odometry   laser odometry from /scan (rf2o_laser_odometry), optional:
                                       the movement from the lidar, so the feet's slips do not add up
  out  /odom       nav_msgs/Odometry   20 Hz, frame odom -> base_link
  out  /tf         odom -> base_link

Parameters: drive_units_per_mps, turn_units_per_radps (the same calibration as the Mega bridge;
they are read from the running mega_bridge every 10 s when it is there).

    ros2 run r2_nav dead_reckoning
"""

import rclpy
from geometry_msgs.msg import TransformStamped
from nav_msgs.msg import Odometry
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Imu
from std_msgs.msg import String
from tf2_msgs.msg import TFMessage

from r2_nav.odometry import DeadReckoning, parse_foot, yaw_of
from r2_nav.spin import spin
from r2_sensors.latest import Latest

import math


class DeadReckoningNode(Node):
    def __init__(self):
        super().__init__("dead_reckoning")
        drive = self.declare_parameter("drive_units_per_mps", 50.0).value
        turn = self.declare_parameter("turn_units_per_radps", 30.0).value
        self.dr = DeadReckoning(drive, turn)
        self.pub_odom = self.create_publisher(Odometry, "/odom", 10)
        self.pub_tf = self.create_publisher(TFMessage, "/tf", 10)
        self.create_subscription(String, "/mega/tx", self._on_tx, 50)
        # The IMU comes at 100 Hz and the laser odometry at 10 Hz, the loop runs at 20 Hz and only
        # wants the newest of each: kept as bytes, deserialized once per tick (Latest)
        self.imu_in, self.laser_in = Latest(Imu), Latest(Odometry)
        self.create_subscription(Imu, "/imu/data", lambda b: self.imu_in.put(self._now(), b),
                                 qos_profile_sensor_data, raw=True)
        self.create_subscription(Odometry, "/odom_rf2o", lambda b: self.laser_in.put(self._now(), b), 10, raw=True)
        # the messages that go out, built once and refilled every tick
        self.odom_msg = Odometry()
        self.odom_msg.header.frame_id, self.odom_msg.child_frame_id = "odom", "base_link"
        self.tf_t = TransformStamped()
        self.tf_t.header.frame_id, self.tf_t.child_frame_id = "odom", "base_link"
        self.tf_msg = TFMessage(transforms=[self.tf_t])
        self.bridge_params = None
        try:
            from rclpy.parameter_client import AsyncParameterClient
            self.bridge_params = AsyncParameterClient(self, "mega_bridge")
        except ImportError:
            pass
        self.create_timer(10.0, self._read_calibration)
        self.create_timer(0.05, self._tick)
        self.get_logger().info("dead reckoning ready: /mega/tx + /imu/data + /odom_rf2o -> /odom")

    def _now(self):
        return self.get_clock().now().nanoseconds * 1e-9

    def _on_tx(self, m):
        foot = parse_foot(m.data)
        if foot is not None:
            self.dr.on_foot(self._now(), *foot)

    def _take_inputs(self):
        """The newest IMU heading and laser odometry since the last tick, with when they arrived."""
        got = self.imu_in.take()
        if got is not None:
            t, m = got
            q = m.orientation
            if not q.x == q.y == q.z == q.w == 0:     # a raw IMU without an orientation: nothing to use
                self.dr.on_imu(t, yaw_of(q.x, q.y, q.z, q.w))
        got = self.laser_in.take()
        if got is not None:
            t, m = got
            q, p = m.pose.pose.orientation, m.pose.pose.position
            self.dr.on_laser(t, p.x, p.y, yaw_of(q.x, q.y, q.z, q.w))

    def _read_calibration(self):
        """The bridge's own calibration (foot_calibrate sets it there)."""
        if self.bridge_params is None or not self.bridge_params.services_are_ready():
            return
        fut = self.bridge_params.get_parameters(["drive_units_per_mps", "turn_units_per_radps"])

        def done(f):
            try:
                vals = [p.double_value for p in f.result().values]
            except Exception:                         # noqa: BLE001 - the bridge went away: keep ours
                return
            if len(vals) == 2 and all(v > 0 for v in vals):
                self.dr.drive_per_mps, self.dr.turn_per_radps = vals
        fut.add_done_callback(done)

    def _tick(self):
        self._take_inputs()
        now = self.get_clock().now()
        x, y, th, v, w = self.dr.step(now.nanoseconds * 1e-9)
        stamp = now.to_msg()
        qz, qw = math.sin(th / 2), math.cos(th / 2)
        o = self.odom_msg
        o.header.stamp = stamp
        o.pose.pose.position.x, o.pose.pose.position.y = x, y
        o.pose.pose.orientation.z, o.pose.pose.orientation.w = qz, qw
        o.twist.twist.linear.x, o.twist.twist.angular.z = v, w
        self.pub_odom.publish(o)
        t = self.tf_t
        t.header.stamp = stamp
        t.transform.translation.x, t.transform.translation.y = x, y
        t.transform.rotation.z, t.transform.rotation.w = qz, qw
        self.pub_tf.publish(self.tf_msg)


def main():
    rclpy.init()
    node = DeadReckoningNode()
    try:
        spin(node)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
