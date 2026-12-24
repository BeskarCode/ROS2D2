# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""What a page may publish through foxglove_bridge. foxglove_bridge 3.6.0 (Lyrical) does not apply
its own client_topic_whitelist: a client advertised and published to /zzz/nowhere and /r2/mode
(checked 2026-12-24). The bridge only listens inside the Pi and every page reaches it through the
web server's relay (ws_relay.py), so the relay reads what the page sends: an advertise of a topic
outside the list closes the connection, and the bridge never accepts a channel it was not told
about, so no message of it reaches ROS. Only the page's direction is read; the bridge's (all the
topic data) is still copied as it is. Standard library only, so it can be tested anywhere."""
import json
import re
import struct

MAX_FRAME = 1 << 20       # a page's message: a command, a JSON setting; nothing near a megabyte


def _no_repeats(pairs):
    keys = [k for k, _ in pairs]
    if len(keys) != len(set(keys)):
        raise ValueError("repeated key")
    return dict(pairs)


class PublishFilter:
    def __init__(self, allowed_regexes, max_frame=MAX_FRAME):
        self.allowed = [re.compile(r) for r in allowed_regexes]
        self.max_frame = max_frame
        self.buf = bytearray()

    def allowed_topic(self, topic):
        return isinstance(topic, str) and any(r.fullmatch(topic) for r in self.allowed)

    def feed(self, data):
        """Bytes from the page: the whole frames among them to pass on (b"" while one is still
        incomplete), or None to close the connection."""
        self.buf += data
        out = bytearray()
        while True:
            n = self._frame_length()
            if n is None:
                return bytes(out)
            if n < 0:
                return None
            raw = bytes(self.buf[:n])
            del self.buf[:n]
            if not self._judge(raw):
                return None
            out += raw

    def _frame_length(self):
        """Length of the first whole frame in buf; None if not all there yet; -1 if refused."""
        b = self.buf
        if len(b) < 2:
            return None
        n, at = b[1] & 0x7F, 2
        if n == 126:
            if len(b) < 4:
                return None
            n, at = struct.unpack("!H", b[2:4])[0], 4
        elif n == 127:
            if len(b) < 10:
                return None
            n, at = struct.unpack("!Q", b[2:10])[0], 10
        if n > self.max_frame:
            return -1
        at += 4 if b[1] & 0x80 else 0
        return at + n if len(b) >= at + n else None

    def _judge(self, raw):
        fin, opcode = raw[0] & 0x80, raw[0] & 0x0F
        if not fin or opcode == 0:
            return False                  # fragments: a page never sends them, and they would hide an advertise
        if opcode != 1:
            return True                   # binary (messages on accepted channels, service calls), ping, close
        n, at = raw[1] & 0x7F, 2
        at += 2 if n == 126 else 8 if n == 127 else 0
        mask = raw[at:at + 4] if raw[1] & 0x80 else b"\x00\x00\x00\x00"
        body = bytes(c ^ mask[i % 4] for i, c in enumerate(raw[at + 4 if raw[1] & 0x80 else at:]))
        try:
            msg = json.loads(body.decode("utf-8"), object_pairs_hook=_no_repeats)
        except ValueError:            # also a repeated key: Python and the bridge might read it differently
            return False
        if not isinstance(msg, dict):
            return False
        if msg.get("op") != "advertise":
            return True
        channels = msg.get("channels")
        return isinstance(channels, list) and all(isinstance(c, dict) and self.allowed_topic(c.get("topic"))
                                                  for c in channels)
