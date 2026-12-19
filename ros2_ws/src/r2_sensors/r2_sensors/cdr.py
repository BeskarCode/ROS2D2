# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Read the few numbers a node needs straight from a message's serialized bytes (a raw
subscription), without building the whole Python message.

rclpy's deserialization builds every field: a Range is a header, a time and seven numbers; an Imu
also three 9-number covariance arrays (~1 ms each on a Pi 4). The navigator and follow get the 9
distance sensors twice over (~190 Range a second), dead_reckoning the IMU's 100 a second. These
read only what they use, from the CDR bytes (little-endian, as DDS sends them on ARM and x86):

    range_of(data)        -> (range, min_range, max_range)         sensor_msgs/Range
    orientation_of(data)  -> (x, y, z, w)                          sensor_msgs/Imu
    pose_of(data)         -> (x, y, qx, qy, qz, qw)                nav_msgs/Odometry

Anything else (a big-endian or XCDR2 header, bytes too short) raises ValueError, and the caller
deserializes the message the usual way instead (deserialize_or).
"""
import struct

CDR_LE = (b"\x00\x01", b"\x00\x03")     # plain CDR and PL_CDR, little-endian (what rmw sends)
_U32 = struct.Struct("<I")


def _body(data):
    if len(data) < 4 or bytes(data[:2]) not in CDR_LE:
        raise ValueError("not little-endian CDR")
    return memoryview(data)[4:]          # offsets and alignment count from after the 4-byte header


def _align(pos, n):
    return (pos + n - 1) // n * n


def _skip_string(b, pos):
    pos = _align(pos, 4)
    (n,) = _U32.unpack_from(b, pos)
    return pos + 4 + n                   # the length counts the closing NUL


def _skip_header(b):
    """std_msgs/Header: stamp (int32 sec, uint32 nanosec) and frame_id."""
    return _skip_string(b, 8)


_RANGE = struct.Struct("<4f")            # field_of_view, min_range, max_range, range


def range_of(data):
    b = _body(data)
    pos = _skip_header(b) + 1            # uint8 radiation_type
    _fov, rmin, rmax, r = _RANGE.unpack_from(b, _align(pos, 4))
    return r, rmin, rmax


_QUAT = struct.Struct("<4d")


def orientation_of(data):
    b = _body(data)
    return _QUAT.unpack_from(b, _align(_skip_header(b), 8))


_POSE = struct.Struct("<7d")             # position x y z, orientation x y z w


def pose_of(data):
    b = _body(data)
    pos = _skip_string(b, _skip_header(b))          # child_frame_id
    x, y, _z, qx, qy, qz, qw = _POSE.unpack_from(b, _align(pos, 8))
    return x, y, qx, qy, qz, qw


_D = struct.Struct("<d")
_TWIST_AT = (7 + 36) * 8                  # after the pose (7 doubles) and its covariance (36)


def speed_of(data):
    """twist.twist.linear.x of a raw nav_msgs/Odometry: how fast the odometry says R2 goes (m/s)."""
    b = _body(data)
    pos = _align(_skip_string(b, _skip_header(b)), 8)
    return _D.unpack_from(b, pos + _TWIST_AT)[0]


def deserialize_or(read, data, msg_type, fallback):
    """read(data), or, if the bytes are not in the expected form, fallback(the deserialized message)."""
    try:
        return read(data)
    except (ValueError, struct.error):
        from rclpy.serialization import deserialize_message
        return fallback(deserialize_message(data, msg_type))
