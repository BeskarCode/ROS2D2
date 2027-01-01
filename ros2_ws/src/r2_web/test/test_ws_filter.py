# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""foxglove_bridge 3.6.0 does not apply its client_topic_whitelist (2026-12-24: a client published
to /zzz/nowhere and /r2/mode). The web server's relay is the only way in, so it reads what the page
sends and lets a page announce (advertise) only topics in the list; the bridge then rejects the
messages of any channel it never accepted."""
import json
import struct

from r2_web.rosbridge_allow import foxglove_parameters
from r2_web.ws_filter import PublishFilter
from r2_web.ws_probe import frame

ALLOWED = foxglove_parameters()["client_topic_whitelist"]


def binary(payload):
    head = bytearray([0x82])
    n = len(payload)
    head += bytes([0x80 | n]) if n < 126 else bytes([0x80 | 126]) + struct.pack("!H", n)
    mask = b"\x01\x02\x03\x04"
    return bytes(head) + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(payload))


def advertise(*topics):
    return frame(json.dumps({"op": "advertise", "channels": [
        {"id": i, "topic": t, "encoding": "json", "schemaName": "std_msgs/msg/String"} for i, t in enumerate(topics)]}))


def test_an_allowed_advertise_and_its_messages_pass_unchanged():
    f = PublishFilter(ALLOWED)
    data = advertise("/pad/foot", "/pad/dome", "/pad/xbox") + binary(b"\x01\x00\x00\x00\x00{}")
    assert f.feed(data) == data


def test_an_advertise_outside_the_list_closes_the_connection():
    for topic in ("/zzz/nowhere", "/r2/mode", "/r2/track_mode", "pad/foot", "/pad/foot/x"):
        assert PublishFilter(ALLOWED).feed(advertise("/pad/foot", topic)) is None, topic


def test_a_frame_split_across_reads_is_judged_when_whole():
    f = PublishFilter(ALLOWED)
    data = advertise("/zzz/nowhere")
    assert f.feed(data[:7]) == b""
    assert f.feed(data[7:]) is None
    g = PublishFilter(ALLOWED)
    ok = advertise("/pad/dome")
    assert g.feed(ok[:5]) + g.feed(ok[5:]) == ok


def test_other_text_ops_pass():
    f = PublishFilter(ALLOWED)
    for op in ({"op": "subscribe", "subscriptions": [{"id": 1, "channelId": 3}]},
               {"op": "unsubscribe", "subscriptionIds": [1]}, {"op": "unadvertise", "channelIds": [0]}):
        data = frame(json.dumps(op))
        assert f.feed(data) == data


def test_fragmented_or_unreadable_frames_close():
    first = bytearray(frame(json.dumps({"op": "advertise", "channels": []})))
    first[0] = 0x01                                   # text, FIN not set: a fragment
    assert PublishFilter(ALLOWED).feed(bytes(first)) is None
    assert PublishFilter(ALLOWED).feed(frame("{not json")) is None
    assert PublishFilter(ALLOWED).feed(frame(json.dumps({"op": "advertise", "channels": [{"id": 1}]}))) is None


def test_a_huge_frame_closes():
    head = bytes([0x81, 0x80 | 127]) + struct.pack("!Q", 50_000_000) + b"\x00\x00\x00\x00"
    assert PublishFilter(ALLOWED).feed(head) is None


def test_the_relay_cuts_a_page_that_advertises_outside_the_list():
    import socket
    import threading
    from r2_web.ws_relay import relay
    page, page_end = socket.socketpair()
    bridge_end, bridge = socket.socketpair()
    t = threading.Thread(target=relay, args=(page_end, bridge_end), kwargs={"client_filter": PublishFilter(ALLOWED)},
                         daemon=True)
    t.start()
    ok = advertise("/pad/foot")
    page.sendall(ok)
    bridge.settimeout(2)            # without the filter in the relay this fails instead of hanging
    page.settimeout(2)
    got = b""
    while len(got) < len(ok):
        got += bridge.recv(4096)
    assert got == ok
    bridge.sendall(b"anything from the bridge")            # the bridge's side is copied as it is
    assert page.recv(4096) == b"anything from the bridge"
    page.sendall(advertise("/r2/mode"))
    assert bridge.recv(4096) == b""                         # closed, and the advertise never got there
    assert page.recv(4096) == b""                           # the page's side closed too


def test_a_repeated_key_closes():
    # Python keeps the last "op", the bridge (Rust) may read the first or fail: never let them disagree
    sneaky = '{"op": "advertise", "channels": [{"id": 1, "topic": "/r2/mode", "encoding": "json", "schemaName": "x"}], "op": "subscribe"}'
    assert PublishFilter(ALLOWED).feed(frame(sneaky)) is None
    nested = '{"op": "advertise", "channels": [{"id": 1, "topic": "/pad/foot", "topic": "/r2/mode"}]}'
    assert PublishFilter(ALLOWED).feed(frame(nested)) is None
