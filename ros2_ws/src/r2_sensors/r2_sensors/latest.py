# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Keep only the newest message of a topic, turned into a Python message only when it is used.

rclpy turns every message that arrives into Python objects (an Imu: a header, three vectors and
three 9-number covariance arrays). A node that reads the IMU's 100 Hz in a 20 Hz loop threw away 4
of every 5. With a raw subscription the bytes are kept as they come (cheap) and deserialized once,
when the loop asks for the newest:

    self.imu = Latest(Imu)
    self.create_subscription(Imu, "/imu/data", lambda b: self.imu.put(self._now(), b), qos, raw=True)
    ...
    got = self.imu.take()          # (arrival time, message) of the newest not taken yet, or None
"""


def _deserialize(data, msg_type):
    from rclpy.serialization import deserialize_message
    return deserialize_message(data, msg_type)


class Latest:
    def __init__(self, msg_type, deserialize=_deserialize):
        self.msg_type = msg_type
        self._deserialize = deserialize
        self._raw = None          # (time, bytes) of the newest, not deserialized yet
        self._msg = None          # (time, message) of the newest deserialized
        self.at = None            # arrival time of the newest

    def put(self, now, data):
        self._raw = (now, data)
        self.at = now

    def peek(self):
        """(time, message) of the newest, deserializing it if needed (once); None before any."""
        if self._raw is not None:
            t, data = self._raw
            self._raw = None
            self._msg = (t, self._deserialize(data, self.msg_type))
        return self._msg

    def take(self):
        """(time, message) of the newest if it arrived since the last take(), else None."""
        if self._raw is None:
            return None
        return self.peek()

    def forget(self):
        self._raw = self._msg = self.at = None
