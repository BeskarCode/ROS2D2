# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""run_summary: a recorded run (messages already read from the bag) -> the console's summary.json."""
import json
import math
from types import SimpleNamespace as NS

from r2_nav.run_summary import msg_to_dict, summarize

T0 = 1_798_100_000.0


def s(topic, t, data):
    return (topic, T0 + t, {"data": data})


def nav(t, state, why="", v=0.0, w=0.0):
    return s("/nav/state", t, json.dumps({"state": state, "why": why, "v": v, "w": w}))


def loop(t, want, seen, drive, turn=0, w_want=0.0, gyro=0.0, warning=""):
    return s("/foot/loop", t, json.dumps({"want": want, "seen": seen, "drive_u": drive, "drive": drive,
                                          "w_want": w_want, "gyro": gyro, "turn_u": turn, "turn": turn,
                                          "warning": warning}))


def odom(t, x, y=0.0, vx=0.0):
    return ("/odom", T0 + t, {"pose": {"pose": {"position": {"x": x, "y": y, "z": 0.0}}},
                              "twist": {"twist": {"linear": {"x": vx}, "angular": {"z": 0.0}}}})


def scan(t, ranges, angle_min=-math.pi, inc=None):
    inc = inc if inc is not None else 2 * math.pi / len(ranges)
    return ("/scan", T0 + t, {"ranges": ranges, "angle_min": angle_min, "angle_increment": inc})


def short_forward_run():
    return [
        s("/r2/mode", 0.0, "forward"),
        nav(0.1, "forward", "clear ahead", v=0.2),
        loop(0.2, 0.2, 0.05, 18),
        odom(0.2, 0.0, vx=0.0),
        odom(2.0, 0.5, vx=0.3),
        nav(2.1, "waiting", "something ahead at 0.48 m"),
        s("/mega/tx", 2.2, "S1:$21"),
        s("/mega/tx", 2.3, "ROS:PAD:F,..."),
        s("/mega/log", 2.4, "AUTO OFF stick"),
        s("/r2/auto_mode/reason", 2.4, "stick"),
        s("/r2/mode", 2.5, ""),
    ]


def test_header_from_a_short_forward_run():
    h = summarize(short_forward_run(), {})["header"]
    assert h["mode"] == "forward" and h["end_reason"] == "stick"
    assert h["duration_s"] == 2.5 and h["start"] == T0 and h["end"] == T0 + 2.5
    assert h["last_why"] == "something ahead at 0.48 m"
    assert abs(h["distance_m"] - 0.5) < 1e-9 and abs(h["max_speed_mps"] - 0.3) < 1e-9


def test_series_are_sampled_at_5_hz():
    msgs = [s("/r2/mode", 0.0, "patrol"), s("/r2/mode", 10.0, "")]
    out = summarize(msgs, {})["series"]
    assert len(out["t"]) == 51 and out["t"][1] == 0.2 and out["t"][-1] == 10.0


def test_last_value_holds_between_messages():
    msgs = [s("/r2/mode", 0.0, "forward"), loop(0.3, 0.2, 0.1, 20), loop(0.9, 0.25, 0.2, 24),
            s("/r2/mode", 1.2, "")]
    se = summarize(msgs, {})["series"]
    assert se["v_want"][:7] == [None, None, 0.2, 0.2, 0.2, 0.25, 0.25]
    assert se["drive"][2] == 20 and se["v_seen"][5] == 0.2


def test_nav_state_changes_become_events_with_their_why():
    ev = summarize(short_forward_run(), {})["events"]
    nav_ev = [e for e in ev if e["kind"] in ("nav", "stop")]
    assert nav_ev[0] == {"t": 0.1, "kind": "nav", "text": "forward: clear ahead"}
    assert nav_ev[1] == {"t": 2.1, "kind": "stop", "text": "waiting: something ahead at 0.48 m"}


def test_a_repeated_nav_state_is_one_event():
    msgs = [nav(0.1, "forward", "clear"), nav(0.2, "forward", "clear"), nav(0.3, "forward", "clear")]
    assert len([e for e in summarize(msgs, {})["events"] if e["kind"] == "nav"]) == 1


def test_pad_lines_are_not_events():
    tx = [e["text"] for e in summarize(short_forward_run(), {})["events"] if e["kind"] == "tx"]
    assert tx == ["S1:$21"]


def test_mega_auto_off_line_is_an_event():
    ev = summarize(short_forward_run(), {})["events"]
    assert {"t": 2.4, "kind": "mega", "text": "AUTO OFF stick"} in ev
    assert ev[-1]["kind"] == "end" and ev[-1]["text"] == "stick"


def test_loop_warnings_are_events_once():
    msgs = [loop(0.2, 0.2, None, 0, warning="no lidar odometry (/odom_rf2o): the feet stay still"),
            loop(0.4, 0.2, None, 0, warning="no lidar odometry (/odom_rf2o): the feet stay still"),
            loop(0.6, 0.2, 0.1, 10)]
    ev = [e for e in summarize(msgs, {})["events"] if e["kind"] == "loop"]
    assert len(ev) == 1 and ev[0]["text"].startswith("no lidar odometry")


def test_front_distance_is_the_lidar_minimum_within_30_degrees():
    n = 360                                          # 1 degree a ray, angle_min -180
    ranges = [5.0] * n
    ranges[180 + 25] = 1.2                           # 25 deg left: counts
    ranges[180 - 40] = 0.4                           # 40 deg right: outside the cone
    ranges[180] = float("inf")                       # straight ahead: nothing
    se = summarize([s("/r2/mode", 0.0, "forward"), scan(0.0, ranges), s("/r2/mode", 0.4, "")], {})["series"]
    assert se["front_m"][0] == 1.2


def test_distance_sensors_become_series_by_name():
    msgs = [s("/r2/mode", 0.0, "forward"), ("/range/tof_left", T0 + 0.1, {"range": 0.8}),
            ("/range/sonar_front", T0 + 0.1, {"range": float("inf")}), s("/r2/mode", 0.4, "")]
    r = summarize(msgs, {})["series"]["ranges"]
    assert r["tof_left"] == [None, 0.8, 0.8] and r["sonar_front"] == [None, None, None]


def test_end_reason_disconnected():
    msgs = [s("/r2/mode", 0.0, "goto"), s("/r2/auto_mode/reason", 3.0, "disconnected"), s("/r2/mode", 3.0, "")]
    h = summarize(msgs, {})["header"]
    assert h["end_reason"] == "disconnected"


def test_an_empty_run_gives_a_valid_summary():
    out = summarize([], {"mode": "forward"})
    assert out["header"]["mode"] == "forward" and out["header"]["duration_s"] == 0.0
    assert out["header"]["end_reason"] == "unknown" and out["series"]["t"] == [0.0]
    json.dumps(out, allow_nan=False)


def test_a_run_without_odom_rf2o_or_ranges_still_summarizes():
    msgs = [s("/r2/mode", 0.0, "free"), nav(0.5, "forward", "open floor"), s("/r2/mode", 1.0, "")]
    out = summarize(msgs, {})
    assert out["header"]["distance_m"] == 0.0 and out["series"]["ranges"] == {}
    assert out["series"]["v_seen"] == [None] * 6


def test_a_clock_jump_back_never_gives_negative_times():
    msgs = [s("/r2/mode", 0.0, "forward"), nav(1.0, "forward", "a"), nav(-30.0, "turning", "b"),
            s("/r2/mode", 2.0, "")]
    out = summarize(msgs, {})
    assert all(e["t"] >= 0 for e in out["events"])
    assert [e["t"] for e in out["events"]] == sorted(e["t"] for e in out["events"])


def test_meta_is_copied_into_the_header():
    h = summarize([], {"mode": "come", "version": "b37fba1", "host": "r2pi5", "sim": True,
                       "recorder_error": "ros2 bag exited with 1"})["header"]
    assert h["version"] == "b37fba1" and h["sim"] is True and h["recorder_error"] == "ros2 bag exited with 1"


def test_summary_is_json_serializable():
    msgs = short_forward_run() + [loop(1.0, 0.2, float("nan"), 10),
                                  ("/imu/data", T0 + 1.0, {"angular_velocity": {"x": 0, "y": 0, "z": float("inf")}})]
    json.dumps(summarize(msgs, {}), allow_nan=False)


def test_msg_to_dict_turns_message_objects_into_dicts():
    m = NS(linear=NS(x=0.2, y=0.0, z=0.0), angular=NS(x=0.0, y=0.0, z=0.5))
    assert msg_to_dict(m) == {"linear": {"x": 0.2, "y": 0.0, "z": 0.0}, "angular": {"x": 0.0, "y": 0.0, "z": 0.5}}
    assert msg_to_dict(NS(data="forward")) == {"data": "forward"}
    assert msg_to_dict(NS(ranges=(1.0, 2.0), angle_min=-1.0)) == {"ranges": [1.0, 2.0], "angle_min": -1.0}
