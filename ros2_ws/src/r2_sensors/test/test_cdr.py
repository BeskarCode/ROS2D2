# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import math
import struct

import pytest

from r2_sensors.cdr import orientation_of, pose_of, range_of, speed_of


class W:
    """A tiny little-endian CDR writer (alignment from after the 4-byte header), for the tests."""

    def __init__(self):
        self.b = bytearray()

    def _pad(self, n):
        while len(self.b) % n:
            self.b.append(0)

    def put(self, fmt, *v):
        self._pad(struct.calcsize("<" + fmt[0]))
        self.b += struct.pack("<" + fmt, *v)

    def string(self, s):
        raw = s.encode() + b"\x00"
        self.put("I", len(raw))
        self.b += raw

    def header(self, frame):
        self.put("i", 1796637926)
        self.put("I", 723485212)
        self.string(frame)

    def bytes(self):
        return b"\x00\x01\x00\x00" + bytes(self.b)


@pytest.mark.parametrize("frame", ["", "tof_front_link", "abc"])     # different paddings
def test_range(frame):
    w = W()
    w.header(frame)
    w.put("B", 1)
    w.put("f", 0.44)
    w.put("f", 0.03)
    w.put("f", 2.0)
    w.put("f", 0.432)
    w.put("f", 0.0)                       # variance (newer Range)
    r, rmin, rmax = range_of(w.bytes())
    assert r == pytest.approx(0.432) and rmin == pytest.approx(0.03) and rmax == pytest.approx(2.0)


def test_range_inf():
    w = W()
    w.header("x")
    w.put("B", 0)
    for v in (0.4, 0.02, 4.0, math.inf):
        w.put("f", v)
    assert math.isinf(range_of(w.bytes())[0])


@pytest.mark.parametrize("frame", ["imu_link", "imu", ""])
def test_orientation(frame):
    w = W()
    w.header(frame)
    for v in (0.1, -0.2, 0.3, 0.9):
        w.put("d", v)
    for v in range(9):                    # the covariance after it is not read
        w.put("d", float(v))
    assert orientation_of(w.bytes()) == (0.1, -0.2, 0.3, 0.9)


@pytest.mark.parametrize("frame,child", [("odom", "base_link"), ("odom", "base_footprint"), ("o", "")])
def test_pose(frame, child):
    w = W()
    w.header(frame)
    w.string(child)
    for v in (1.5, -2.25, 0.0, 0.0, 0.0, 0.38, 0.92):
        w.put("d", v)
    assert pose_of(w.bytes()) == (1.5, -2.25, 0.0, 0.0, 0.38, 0.92)


@pytest.mark.parametrize("child", ["base_link", "", "b"])
def test_speed(child):
    w = W()
    w.header("odom")
    w.string(child)
    for v in (1.5, -2.25, 0.0, 0.0, 0.0, 0.38, 0.92):     # pose
        w.put("d", v)
    for v in range(36):                                   # its covariance
        w.put("d", 9.0)
    for v in (0.18, 0.01, 0.0, 0.0, 0.0, -0.3):           # twist: linear x y z, angular x y z
        w.put("d", v)
    assert speed_of(w.bytes()) == 0.18


def test_not_little_endian_cdr_is_refused():
    with pytest.raises(ValueError):
        range_of(b"\x00\x00\x00\x00" + bytes(40))      # big-endian
    with pytest.raises((ValueError, struct.error)):
        range_of(b"\x00\x01\x00\x00")                    # too short


def test_against_rclpy_serialization():
    """On the Pi: the bytes rclpy really sends."""
    ser = pytest.importorskip("rclpy.serialization")
    from nav_msgs.msg import Odometry
    from sensor_msgs.msg import Imu, Range
    m = Range(radiation_type=1, field_of_view=0.44, min_range=0.03, max_range=2.0, range=0.5)
    m.header.frame_id = "tof_front_right_link"
    assert range_of(ser.serialize_message(m)) == pytest.approx((0.5, 0.03, 2.0))
    i = Imu()
    i.header.frame_id = "imu_link"
    i.orientation.x, i.orientation.y, i.orientation.z, i.orientation.w = 0.1, 0.2, 0.3, 0.927
    i.orientation_covariance = [0.01] * 9
    assert orientation_of(ser.serialize_message(i)) == pytest.approx((0.1, 0.2, 0.3, 0.927))
    o = Odometry()
    o.header.frame_id, o.child_frame_id = "odom", "base_link"
    o.pose.pose.position.x, o.pose.pose.position.y = 1.25, -0.5
    o.pose.pose.orientation.z, o.pose.pose.orientation.w = 0.38, 0.925
    assert pose_of(ser.serialize_message(o)) == pytest.approx((1.25, -0.5, 0.0, 0.0, 0.38, 0.925))
    o.twist.twist.linear.x = 0.18
    assert speed_of(ser.serialize_message(o)) == pytest.approx(0.18)
