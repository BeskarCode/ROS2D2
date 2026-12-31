# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""run_summary: a recorded run (messages already read from the bag) -> the console's summary.json."""
import json
import math
from types import SimpleNamespace as NS

from r2_nav.run_summary import msg_to_dict, summarize

T0 = 1_798_100_000.0


def s(topic, t, data):
    return (topic, T0 + t, {"data": data})


def nav(t, state, why="", v=0.0, w=0.0, stops=None, filtered=None, raw=None):
    d = {"state": state, "why": why, "v": v, "w": w}
    for k, val in (("stops", stops), ("filtered", filtered), ("raw", raw)):
        if val is not None:
            d[k] = val
    return s("/nav/state", t, json.dumps(d))


def loop(t, want, seen, drive, turn=0, w_want=0.0, gyro=0.0, warning=""):
    return s("/foot/loop", t, json.dumps({"want": want, "seen": seen, "drive_u": drive, "drive": drive,
                                          "w_want": w_want, "gyro": gyro, "turn_u": turn, "turn": turn,
                                          "warning": warning}))


def odom(t, x, y=0.0, vx=0.0, yaw=0.0):
    q = {"x": 0.0, "y": 0.0, "z": math.sin(yaw / 2), "w": math.cos(yaw / 2)}
    return ("/odom", T0 + t, {"pose": {"pose": {"position": {"x": x, "y": y, "z": 0.0}, "orientation": q}},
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
    head = [{k: e[k] for k in ("t", "kind", "text")} for e in nav_ev]
    assert head[0] == {"t": 0.1, "kind": "nav", "text": "forward: clear ahead"}
    assert head[1] == {"t": 2.1, "kind": "stop", "text": "waiting: something ahead at 0.48 m"}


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




def test_each_decision_keeps_what_the_sensors_measured():
    out = summarize([nav(0, "forward", "clear", v=0.2, w=0.0, stops={"sonar_front": 1.2}, filtered={"sonar_front": 1.25},
                         raw={"sonar_front": 1.3}),
                     nav(0.4, "waiting", "something ahead", stops={"sonar_front": 0.0, "lidar": None},
                         filtered={"sonar_front": 0.45}, raw={"sonar_front": 0.25})], {})
    ev = [e for e in out["events"] if e["kind"] in ("nav", "stop")]
    assert ev[0]["v"] == 0.2 and ev[0]["filtered"] == {"sonar_front": 1.25}
    assert ev[1]["kind"] == "stop" and ev[1]["raw"] == {"sonar_front": 0.25} and ev[1]["stops"]["lidar"] is None


def test_a_nav_state_without_the_snapshot_still_summarizes():
    out = summarize([nav(0, "forward", "clear")], {})
    e = out["events"][0]
    assert e["stops"] == {} and e["filtered"] == {} and e["raw"] == {} and e["v"] == 0.0


def test_a_snapshot_with_null_or_odd_values_keeps_none():
    out = summarize([s("/nav/state", 0, json.dumps({"state": "forward", "stops": None, "filtered": {"a": "x", "b": 0.5},
                                                     "raw": [1, 2]}))], {})
    e = out["events"][0]
    assert e["stops"] == {} and e["filtered"] == {"a": None, "b": 0.5} and e["raw"] == {} and e["v"] is None
    json.dumps(out, allow_nan=False)


def test_summary_version_is_4():
    assert summarize([], {})["header"]["summary_version"] == 4


def test_pose_series_from_odom():
    out = summarize([odom(0, 0.0), odom(1.0, 0.5, 0.2, yaw=math.pi / 2)], {})
    se = out["series"]
    assert se["x"][-1] == 0.5 and se["y"][-1] == 0.2 and abs(se["yaw"][-1] - math.pi / 2) < 1e-3


def test_why_series_holds_the_why_in_force():
    out = summarize([nav(0, "forward", "clear ahead"), nav(1.0, "waiting", "something ahead at 0.48 m")], {})
    assert out["series"]["why"][0] == "clear ahead" and out["series"]["why"][-1] == "something ahead at 0.48 m"


def test_scan_is_kept_once_a_second_one_beam_in_four():
    msgs = [scan(i * 0.1, [1.0 + 0.001 * k for k in range(360)]) for i in range(31)]    # 3 s at 10 Hz
    sc = summarize(msgs, {})["scan"]
    assert sc["t"] == [0.0, 1.0, 2.0, 3.0] and len(sc["ranges"][0]) == 90
    assert sc["ranges"][0][1] == 1.0 and abs(sc["angle_step"][0] - 4 * 2 * math.pi / 360) < 1e-6


def test_scan_non_finite_is_null():
    sc = summarize([scan(0, [float("inf")] * 8 + [0.5] * 8)], {})["scan"]
    assert sc["ranges"][0][:2] == [None, None] and sc["ranges"][0][-1] == 0.5


def test_scan_beam_count_can_change_mid_run():
    sc = summarize([scan(0, [1.0] * 360), scan(1.0, [1.0] * 720)], {})["scan"]
    assert [len(r) for r in sc["ranges"]] == [90, 180]
    assert abs(sc["angle_step"][1] - 4 * 2 * math.pi / 720) < 1e-6


def test_a_long_run_keeps_at_most_1200_scans():
    msgs = [scan(i * 1.0, [2.0] * 40) for i in range(3000)]
    sc = summarize(msgs, {})["scan"]
    assert len(sc["t"]) <= 1200 and sc["t"][0] == 0.0 and sc["t"][-1] >= 2990


def test_no_scan_no_key():
    assert "scan" not in summarize([odom(0, 0.0)], {})


def test_a_16_s_run_summary_stays_small():
    msgs = [scan(i * 0.1, [2.0] * 360) for i in range(160)] + [odom(i * 0.1, i * 0.01) for i in range(160)]
    msgs.sort(key=lambda m: m[1])
    assert len(json.dumps(summarize(msgs, {}), allow_nan=False)) < 80_000


BY = {"sensor": "tof_floor", "why": "no floor", "reading": None, "limits": [0.36, 0.45]}


def test_each_decision_keeps_who_stopped_it_and_the_floor_limits():
    st = {"state": "stop", "why": "STOP: tof_floor", "stopped_by": BY, "floor": {"tof_floor": [0.36, 0.45]}}
    out = summarize([nav(0, "forward", "clear"), s("/nav/state", 1, json.dumps(st)),
                     s("/nav/state", 2, json.dumps({**st, "stopped_by": {**BY, "sensor": "tof_front", "reading": 0.2, "limits": 0.32}})),
                     s("/nav/state", 3, json.dumps({**st, "stopped_by": None}))], {})
    ev = [e for e in out["events"] if e["kind"] in ("nav", "stop")]
    assert ev[0]["stopped_by"] is None and ev[0]["floor"] == {}
    assert ev[1]["stopped_by"] == BY and ev[1]["floor"] == {"tof_floor": [0.36, 0.45]}
    assert len(ev) == 3 and ev[2]["stopped_by"]["limits"] == 0.32          # another sensor: another decision; none: not


def test_follow_state_changes_are_decisions_too():
    f = {"state": "following", "v": 0.3, "w": 0.0, "stopped_by": None, "floor": {"tof_floor": [0.36, 0.45]}}
    for topic in ("/follow/state", "/come/state"):
        out = summarize([s(topic, 0, json.dumps(f)), s(topic, 0.2, json.dumps(f)),
                         s(topic, 1, json.dumps({**f, "state": "waiting", "v": 0.0})),
                         s(topic, 2, json.dumps({**f, "state": "waiting", "v": 0.0, "stopped_by": BY}))], {})
        ev = [e for e in out["events"] if e["kind"] in ("nav", "stop")]
        assert [e["kind"] for e in ev] == ["nav", "nav", "stop"]           # waiting beside the person is no stop
        assert ev[2]["stopped_by"]["sensor"] == "tof_floor" and ev[0]["v"] == 0.3
        assert out["series"]["nav_state"][0] == "following"


def test_an_odd_stopped_by_does_not_break_the_summary():
    for bad in (3, "x", {"why": "no floor"}, {"sensor": "a", "limits": "x", "reading": "y"}):
        out = summarize([s("/nav/state", 0, json.dumps({"state": "stop", "stopped_by": bad, "floor": {"a": 3, "b": [1, 2]}}))], {})
        json.dumps(out, allow_nan=False)
        assert out["events"][0]["floor"] == {"b": [1, 2]}


def test_the_scans_stay_evenly_spaced_when_a_long_run_is_thinned(monkeypatch):
    from r2_nav import run_summary
    monkeypatch.setattr(run_summary, "SCAN_MAX", 6)
    s = run_summary._ScanSampler()
    for t in range(30):
        s.put(float(t), {"angle_min": 0.0, "angle_increment": 0.1, "ranges": [1.0]})
    gaps = {b - a for a, b in zip(s.t, s.t[1:])}
    assert len(gaps) == 1, s.t


def test_the_distance_ahead_counts_how_the_lidar_is_turned_on_r2():
    ranges = [5.0] * 360
    ranges[90] = 1.0                                     # the lidar's own -90 deg
    msgs = [s("/r2/mode", 0.0, "forward"), scan(0.0, ranges), s("/r2/mode", 0.4, "")]
    assert summarize(list(msgs), {})["series"]["front_m"][0] == 5.0
    out = summarize(list(msgs), {"lidar": {"x": 0.47, "y": 0.0, "yaw": math.radians(93)}})
    assert out["series"]["front_m"][0] == 1.0 and out["header"]["lidar"]["x"] == 0.47
