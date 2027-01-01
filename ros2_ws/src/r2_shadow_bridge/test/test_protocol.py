# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
from r2_shadow_bridge.protocol import (command_allowed, dome_line, dome_tick, foot_line, foot_tick,
                                       is_error, parse_auto_line, parse_track_line, twist_to_units, bind_lines,
                                       parse_bind_reply, lines_for_mega_line, auto_transition,
                                       units_to_twist, calibration_factor, is_auto_off_error)

PREFIXES = ["MD:", "S1:", "S3:"]


def test_dome_line():
    assert dome_line(25, 80) == "ROS:DOME:25\n"
    assert dome_line(-40, 80) == "ROS:DOME:-40\n"


def test_dome_line_is_clamped():
    assert dome_line(200, 80) == "ROS:DOME:80\n"
    assert dome_line(-200, 80) == "ROS:DOME:-80\n"
    assert dome_line(30, 0) == "ROS:DOME:0\n"


def test_allowed_commands():
    assert command_allowed("MD:12", PREFIXES)
    assert command_allowed("s1::SE01", PREFIXES)
    assert command_allowed("  S3:#01  ", PREFIXES)


def test_rejected_commands():
    assert not command_allowed("DM:80", PREFIXES)          # the dome goes through /dome/speed_cmd
    assert not command_allowed("ROS:FOOT:40,0", PREFIXES)  # and the feet through /foot/cmd_vel
    assert not command_allowed("", PREFIXES)
    assert not command_allowed("MD:1\nDM:80", PREFIXES)   # no smuggling a second line


def test_is_error():
    assert is_error("ERR Invalid DM speed")
    assert not is_error("OK marcDuinoButtonPush(1, 12)")


def test_dome_tick_repeats_while_turning():
    assert dome_tick(True, 30, True, 80) == ("ROS:DOME:30\n", False)
    assert dome_tick(True, -30, False, 80) == ("ROS:DOME:-30\n", False)


def test_dome_tick_one_stop_then_silence_at_zero():
    line, stopped = dome_tick(True, 0, False, 80)        # was turning, now wants 0
    assert (line, stopped) == ("ROS:DOME:0\n", True)
    assert dome_tick(True, 0, stopped, 80) == (None, True)   # still 0: say nothing


def test_dome_tick_one_stop_then_silence_when_stale():
    line, stopped = dome_tick(False, 30, False, 80)      # the tracker went quiet
    assert (line, stopped) == ("ROS:DOME:0\n", True)
    assert dome_tick(False, 30, stopped, 80) == (None, True)


def test_dome_tick_speaks_again_when_turning_resumes():
    assert dome_tick(True, 25, True, 80) == ("ROS:DOME:25\n", False)


def test_dome_tick_clamped_to_zero_counts_as_stop():
    assert dome_tick(True, 30, True, 0) == (None, True)


def test_dome_line_uses_ros_prefix():
    assert dome_line(10, 80).startswith("ROS:DOME:")


def test_foot_line():
    assert foot_line(20, -5) == "ROS:FOOT:20,-5\n"


def test_twist_to_units_scales_and_rounds():
    assert twist_to_units(0.4, 0.0, 50, 30, 0.4, 0.6) == (20, 0)
    assert twist_to_units(0.11, -0.5, 50, 30, 0.4, 0.6) == (6, -15)


def test_twist_to_units_clamps_to_max_speed():
    assert twist_to_units(2.0, -3.0, 50, 30, 0.4, 0.6) == twist_to_units(0.4, -0.6, 50, 30, 0.4, 0.6)


def test_twist_to_units_clamps_to_127():
    assert twist_to_units(5.0, 5.0, 1000, 1000, 10, 10) == (127, 127)


def test_foot_tick_sends_while_moving():
    assert foot_tick(True, True, 20, -5, True) == ("ROS:FOOT:20,-5\n", False)


def test_foot_tick_one_stop_then_silence():
    line, stopped = foot_tick(False, True, 20, 0, False)      # cmd_vel went quiet
    assert (line, stopped) == ("ROS:FOOT:0,0\n", True)
    assert foot_tick(False, True, 20, 0, stopped) == (None, True)
    line, stopped = foot_tick(True, True, 0, 0, False)        # asked for 0
    assert (line, stopped) == ("ROS:FOOT:0,0\n", True)


def test_foot_tick_silent_when_auto_off():
    assert foot_tick(True, False, 20, 0, False) == (None, True)


def test_parse_auto_lines():
    assert parse_auto_line("AUTO ON") == (True, "goto")
    assert parse_auto_line("AUTO OFF boot") == (False, "boot")
    assert parse_auto_line("AUTO OFF stick") == (False, "stick")
    assert parse_auto_line("OK forwarded to Serial1") is None
    assert parse_auto_line("AUTO MAYBE") is None
    assert parse_auto_line("AUTO OFF") is None


def test_units_to_twist_inverts_twist_to_units():
    assert units_to_twist(20, 15, 50, 30) == (0.4, 0.5)
    assert twist_to_units(0.4, 0.5, 50, 30, 0.4, 0.6) == (20, 15)


def test_calibration_factor_drive():
    # 20 units for 3 s covered 1.2 m -> 0.4 m/s -> 50 units per m/s
    assert abs(calibration_factor(20, 1.2, 3.0, turning=False) - 50.0) < 1e-9


def test_calibration_factor_turn():
    # 15 units for 4 s made one full turn -> pi/2 rad/s -> 15 / (pi/2) units per rad/s
    assert abs(calibration_factor(15, 1.0, 4.0, turning=True) - 9.549) < 0.001


def test_twist_to_units_nan_or_inf_means_stop():
    nan, inf = float("nan"), float("inf")
    assert twist_to_units(nan, 0.0, 50, 30, 0.4, 0.6) == (0, 0)
    assert twist_to_units(0.4, nan, 50, 30, 0.4, 0.6) == (0, 0)
    assert twist_to_units(inf, 0.0, 50, 30, 0.4, 0.6) == (0, 0)


def test_parse_auto_line_after_marcduino_echo():
    # The MarcDuino echo can leave a partial line in front of the Mega's own line
    assert parse_auto_line("[MD] xyzAUTO OFF stick") == (False, "stick")
    assert parse_auto_line("[MD] *ON00AUTO ON") == (True, "goto")
    assert parse_auto_line("NOT AUTO ONLY") is None


def test_foot_auto_off_error_means_the_mode_is_off():
    assert is_auto_off_error("ERR FOOT AUTO OFF")
    assert not is_auto_off_error("ERR Invalid DM speed")


def test_parse_track_lines():
    assert parse_track_line("TRACK ON") == (True, "")
    assert parse_track_line("TRACK OFF boot") == (False, "boot")
    assert parse_track_line("TRACK OFF controller") == (False, "controller")
    assert parse_track_line("[MD] *ON00TRACK OFF pi") == (False, "pi")
    assert parse_track_line("TRACK OFF") is None
    assert parse_track_line("AUTO ON") is None


def test_auto_and_track_lines_do_not_mix():
    assert parse_auto_line("TRACK ON") is None
    assert parse_auto_line("TRACK OFF button") is None


def test_auto_on_with_mode():
    assert parse_auto_line("AUTO ON follow") == (True, "follow")
    assert parse_auto_line("[MD] *ON00AUTO ON patrol") == (True, "patrol")
    assert parse_auto_line("AUTO ON bogus!") is None


def test_auto_on_plain_is_goto():
    assert parse_auto_line("AUTO ON") == (True, "goto")


def test_bind_lines_clear_first():
    assert bind_lines({}) == ["ROS:BIND:CLEAR\n"]
    assert bind_lines({"FOOT_UP": "patrol", "FOOT_PS_L2": "goto"}) == [
        "ROS:BIND:CLEAR\n", "ROS:BIND:FOOT_PS_L2,goto\n", "ROS:BIND:FOOT_UP,patrol\n"]


def test_bind_lines_take_the_come_mode():
    assert bind_lines({"FOOT_UP_PS": "come"}) == ["ROS:BIND:CLEAR\n", "ROS:BIND:FOOT_UP_PS,come\n"]


def test_parse_bind_reply():
    assert parse_bind_reply("BIND OK FOOT_UP follow") == ("OK", "FOOT_UP", "follow")
    assert parse_bind_reply("BIND OK FOOT_UP_PS come") == ("OK", "FOOT_UP_PS", "come")
    assert parse_bind_reply("BIND CLEAR") == ("CLEAR",)
    assert parse_bind_reply("BIND RESET") == ("RESET",)
    assert parse_bind_reply("ERR BIND FULL") == ("ERR", "BIND FULL")
    assert parse_bind_reply("ERR unknown combo") == ("ERR", "unknown combo")
    assert parse_bind_reply("AUTO ON") is None


def test_bridge_resends_bindings_after_boot():
    b = {"FOOT_PS_L2": "goto"}
    assert lines_for_mega_line("AUTO OFF boot", b) == bind_lines(b)
    assert lines_for_mega_line("[MD] xAUTO OFF boot", b) == bind_lines(b)
    assert lines_for_mega_line("AUTO OFF stick", b) == []
    assert lines_for_mega_line("AUTO ON goto", b) == []


def test_auto_transition_sounds():
    assert auto_transition("", True, "follow") == ("follow", "", ("sound_on", "follow"))
    assert auto_transition("goto", True, "follow") == ("follow", "", ("sound_on", "follow"))   # switch
    assert auto_transition("follow", True, "follow") == ("follow", "", None)
    assert auto_transition("follow", False, "button") == ("", "button", ("sound_off", "follow"))
    assert auto_transition("follow", False, "stick") == ("", "stick", ("sound_off", "follow"))
    assert auto_transition("follow", False, "pi") == ("", "pi", ("sound_off", "follow"))


def test_auto_transition_quiet_off_reasons():
    assert auto_transition("follow", False, "boot") == ("", "boot", None)
    assert auto_transition("follow", False, "disconnected") == ("", "disconnected", None)
    assert auto_transition("", False, "button") == ("", "button", None)


def test_pad_line_formats_a_virtual_nav():
    from r2_shadow_bridge.protocol import pad_line
    assert pad_line("D", 0x280, 128, 128) == "ROS:PAD:D,0280,128,128\n"
    assert pad_line("F", 0, 0, 255) == "ROS:PAD:F,0000,0,255\n"


def test_pad_line_clamps_to_the_nav_ranges():
    from r2_shadow_bridge.protocol import pad_line
    assert pad_line("F", 0xFFFF, -5, 300) == "ROS:PAD:F,03FF,0,255\n"


def test_parse_pad_report():
    from r2_shadow_bridge.protocol import parse_pad_report
    assert parse_pad_report("PAD F:real D:none") == {"F": "real", "D": "none"}
    assert parse_pad_report("PAD F:virtual D:virtual") == {"F": "virtual", "D": "virtual"}
    assert parse_pad_report("PAD F:bad D:none") is None
    assert parse_pad_report("AUTO ON") is None


def test_dome_goes_through_with_face_tracking_or_an_automatic_mode():
    # the firmware moves the dome from ROS:DOME: while face tracking OR the autonomous mode is on
    # (domeTrackerActive): Patrol, Free roam and Follow a colour drive the dome without face tracking
    from r2_shadow_bridge.protocol import dome_allowed
    assert dome_allowed(True, False) and dome_allowed(False, True) and dome_allowed(True, True)
    assert not dome_allowed(False, False)


def test_unknown_mode_refusal_names_the_firmware():
    from r2_shadow_bridge.protocol import bind_refusal
    assert "update the Mega firmware" in bind_refusal("unknown mode")
    assert bind_refusal("BIND FULL") == "BIND FULL"


def test_bind_refusal_goes_to_the_console_log():
    """Final review I5: the console's Mega log shows the hint, not only the raw ERR."""
    from r2_shadow_bridge.protocol import bind_log_line
    assert "update the Mega firmware" in bind_log_line(("ERR", "unknown mode"))
    assert bind_log_line(("ERR", "BIND FULL")).endswith("BIND FULL")
    assert bind_log_line(("OK", "FOOT_UP", "goto")) is None


def test_parse_pad_cut():
    from r2_shadow_bridge.protocol import parse_pad_cut
    assert parse_pad_cut("PAD CUT F") == "F"
    assert parse_pad_cut("PAD CUT D\r") == "D"
    assert parse_pad_cut("PAD CUT X") is None
    assert parse_pad_cut("PAD F:real D:none") is None


from r2_shadow_bridge.protocol import CALIBRATE_MAX_UNITS, foot_source


def test_calibration_units_win_over_the_navigation_while_fresh():
    # the 'come' mode publishes a still Twist 10 times a second: it must not cut a calibration run
    assert foot_source((40, 0), True, (0, 0), True) == ((40, 0), True)


def test_navigation_back_when_the_calibration_stops():
    assert foot_source((40, 0), False, (5, 3), True) == ((5, 3), True)
    assert foot_source((40, 0), False, (5, 3), False) == ((5, 3), False)


def test_calibration_units_are_capped():
    assert foot_source((500, -500), True, (0, 0), False) == ((CALIBRATE_MAX_UNITS, -CALIBRATE_MAX_UNITS), True)
    assert CALIBRATE_MAX_UNITS == 40


from r2_shadow_bridge.protocol import switched_on


def test_calibration_starts_only_when_the_mode_is_switched_on():
    assert not switched_on([True])                 # already on when it started: not by itself
    assert not switched_on([False])
    assert switched_on([False, True])
    assert switched_on([True, False, True])
    assert not switched_on([])


from r2_shadow_bridge.protocol import impact_lines


def test_an_impact_switches_the_autonomous_mode_off():
    # the Mega stops the feet the moment the mode goes off; with it off the feet are the stick's
    assert impact_lines(True) == ["ROS:AUTO:0\n"]
    assert impact_lines(False) == []


from r2_shadow_bridge.protocol import BindWatch


def test_bindings_sent_again_until_the_mega_confirms_them():
    w = BindWatch(retry_s=2.0, tries=5)
    w.sent(0.0, {"FOOT_PS_L2": "come", "FOOT_UP_PS": "free"})
    assert not w.due(1.0)                       # give it time to answer
    assert w.due(2.0)                           # no BIND OK: send them all again
    w.sent(2.0, {"FOOT_PS_L2": "come", "FOOT_UP_PS": "free"})
    w.reply(("OK", "FOOT_PS_L2", "come"))
    assert w.due(4.0)                           # one still missing
    w.reply(("OK", "FOOT_UP_PS", "free"))
    assert not w.due(10.0)                      # all confirmed


def test_a_refused_binding_does_not_retry_for_ever():
    w = BindWatch(retry_s=2.0, tries=3)
    for t in (0.0, 2.0, 4.0):
        w.sent(t, {"FOOT_DOWN_PS": "gestures"})   # a mode this firmware does not know
    assert not w.gave_up(5.0)                     # the last answer may still be on its way
    assert not w.due(6.0) and w.gave_up(6.0)
    assert not w.gave_up(7.0)                     # said once


def test_nothing_to_bind_nothing_to_wait_for():
    w = BindWatch(retry_s=2.0, tries=3)
    w.sent(0.0, {})
    assert not w.due(5.0)


def test_the_bridge_drives_the_navigation_by_measured_speed_not_the_calibration():   # wiring, read as text
    from pathlib import Path
    src = Path(__file__).parents[1].joinpath("r2_shadow_bridge/mega_bridge_node.py").read_text(encoding="utf-8")
    assert 'p("auto_max_units", 35)' in src and "if not cal_fresh:" in src and "self.loop.step(" in src
    assert "no lidar odometry" in src           # no measure, no drive: the loop would push to its ceiling


from r2_shadow_bridge.protocol import SpeedWatch


def _drive(w, asked, speed, t0, s, dt=0.1, x0=0.0):
    """R2 at `speed` m/s (lidar odometry every dt) while the navigation asks `asked`: any alarm?"""
    hits, t, x = [], t0, x0
    while t < t0 + s - 1e-9:
        w.pose(t, x, 0.0)
        hits.append(w.runaway(t, asked))
        t += dt
        x += speed * dt
    return any(hits), x


def test_the_runaway_of_2026_12_19_is_caught():
    # asked 0.05-0.16 m/s, it went 0.23, 0.36, 0.47 m/s
    w = SpeedWatch()
    hit, _ = _drive(w, 0.1, 0.4, 0.0, 1.0)
    assert hit


def test_going_as_asked_is_fine():
    w = SpeedWatch()
    assert not _drive(w, 0.3, 0.33, 0.0, 3.0)[0]


def test_a_glitch_of_the_odometry_is_not_a_runaway():
    w = SpeedWatch()
    _, x = _drive(w, 0.1, 0.1, 0.0, 1.0)
    w.pose(1.0, x + 0.3, 0.0)                # one scan matched 30 cm off
    assert not w.runaway(1.0, 0.1)
    w.pose(1.1, x + 0.01, 0.0)
    assert not w.runaway(1.1, 0.1)


def test_still_moving_after_a_stop_is_a_runaway():
    w = SpeedWatch()
    assert _drive(w, 0.0, 0.3, 0.0, 1.0)[0]


def _spin(w, w_radps, r, creep=0.0, s=3.0, asked=0.0):
    """R2 turning at w_radps round a point r m to its side (one foot slips), its middle creeping besides."""
    import math as m
    hit = False
    for i in range(int(s / 0.1)):
        a = w_radps * i * 0.1
        w.pose(i * 0.1, r * m.sin(a) + creep * i * 0.1, r * (1 - m.cos(a)), a)
        hit = w.runaway(i * 0.1, asked) or hit
    return hit


def test_turning_on_one_foot_is_not_a_runaway():
    # 2026-12-31 12:29 and 12:32: asked to turn on the spot, its middle went at 0.16-0.17 and the mode went off
    assert not _spin(SpeedWatch(), 0.52, 0.33)


def test_really_running_away_while_it_turns_still_stops_it():
    assert _spin(SpeedWatch(), 0.52, 0.0, creep=0.45)
    assert _spin(SpeedWatch(), 0.02, 0.0, creep=0.2)            # and hardly turning, as before


def test_no_odometry_no_alarm():
    assert not SpeedWatch().runaway(5.0, 0.0)


def test_the_bridge_watches_the_speed_with_the_lidar_odometry():   # wiring, read as text
    from pathlib import Path
    src = Path(__file__).parents[1].joinpath("r2_shadow_bridge/mega_bridge_node.py").read_text(encoding="utf-8")
    assert '"/odom_rf2o"' in src and "self.speed_watch.runaway(" in src and "self._stop_auto(" in src


def test_speed_along_the_front_has_a_sign():
    import math as m
    w = SpeedWatch()
    for i in range(6):                                   # facing 90 deg (left), going that way
        w.pose(i * 0.1, 0.0, 0.05 * i, m.pi / 2)
    assert abs(w.along(0.3) - 0.5) < 1e-6
    w2 = SpeedWatch()
    for i in range(6):                                   # facing ahead, going backwards
        w2.pose(i * 0.1, -0.02 * i, 0.0, 0.0)
    assert abs(w2.along(0.3) + 0.2) < 1e-6
    assert SpeedWatch().along(0.3) is None


def test_the_bridge_turns_by_the_imu_gyro():   # wiring, read as text
    from pathlib import Path
    src = Path(__file__).parents[1].joinpath("r2_shadow_bridge/mega_bridge_node.py").read_text(encoding="utf-8")
    assert '"/imu/data"' in src and "self.turn_loop.step(" in src and "turn_ask(" in src
    assert 'p("auto_max_turn_units", 40)' in src and 'p("auto_min_turn", 0.5)' in src and 'p("auto_min_turn_driving", 0.1)' in src and "no IMU turn rate" in src and "the other way" in src


def test_a_loop_that_gives_up_turns_the_mode_off_with_a_sound():   # wiring, read as text
    from pathlib import Path
    src = Path(__file__).parents[1].joinpath("r2_shadow_bridge/mega_bridge_node.py").read_text(encoding="utf-8")
    assert 'p("stop_sound", "S1:$11")' in src and "self._stop_sound()" in src
    assert "def _loop_gave_up(" in src and "self._loop_gave_up(" in src


def test_a_stop_asked_gives_r2_a_second_to_brake_before_it_counts_as_a_runaway():
    # 2026-12-19 21:13: the navigation asked 0 (an obstacle) at 0.20 m/s; braking, R2 was still at
    # 0.17 and the watch called it a runaway
    w = SpeedWatch()
    t = 0.0
    for i in range(30):
        w.pose(t, 0.2 * t, 0.0)
        assert not w.runaway(t, 0.2 if t < 0.8 else 0.0), t
        t += 0.05
    for i in range(30):                                     # still at 0.2 well after the stop: runaway
        w.pose(t, 0.2 * t, 0.0)
        hit = w.runaway(t, 0.0)
        t += 0.05
    assert hit


B = {"FOOT_PS_L2": "forward", "FOOT_DOWN_PS": "gestures"}   # sorted: FOOT_DOWN_PS goes first


def test_a_refused_combo_is_not_sent_again():
    w = BindWatch(retry_s=2.0, tries=8)
    w.sent(0.0, B, fresh=True)
    w.reply(("CLEAR",)); w.reply(("ERR", "unknown mode")); w.reply(("OK", "FOOT_PS_L2", "forward"))
    assert w.rejected == {"FOOT_DOWN_PS"} and not w.pending and not w.due(10.0)


def test_a_second_boot_retries_again():
    w = BindWatch(retry_s=2.0, tries=2)
    w.sent(0.0, B, fresh=True); w.sent(2.0, B)
    assert w.gave_up(4.0)
    w.sent(100.0, B, fresh=True)                         # the Mega booted again
    assert not w.gave_up(102.0) and w.due(102.0)


def test_lost_replies_are_retried():
    w = BindWatch(retry_s=2.0, tries=8)
    w.sent(0.0, B, fresh=True)                           # nothing came back
    assert w.due(2.0)


from r2_shadow_bridge.protocol import BootGate


def test_after_the_port_opens_nothing_goes_until_the_mega_says_it_booted():
    # 2026-12-24 on the lab Mega: 76 bytes sent 3 s after opening, while the Mega still booted (~5 s),
    # overran its 64-byte buffer; the cut "ROS:BIND:FOOT_PS_L2,forwa" joined the next line -> ERR unknown mode
    g = BootGate(timeout_s=8.0)
    g.opened(0.0)
    assert g.waiting
    assert not g.due(7.9)
    assert g.booted() is True                   # "AUTO OFF boot": time to say hello
    assert not g.waiting
    assert g.booted() is False                  # a later boot line (the answer to ROS:AUTO:?) is not a new hello


def test_a_mega_that_never_says_it_booted_gets_the_hello_after_the_timeout():
    # a Mega that did not reset when the port opened prints no boot banner
    g = BootGate(timeout_s=8.0)
    g.opened(0.0)
    assert g.due(8.0)
    g.release()
    assert not g.waiting and not g.due(20.0)


def test_before_any_port_the_gate_is_not_waiting():
    g = BootGate()
    assert not g.waiting and not g.due(100.0) and g.booted() is False


import json as _json

from r2_shadow_bridge.protocol import loop_json


def test_loop_json_has_the_journal_fields():
    d = _json.loads(loop_json(0.2, 0.18, 21.4, 21, 0.5, 0.45, 30.2, 30))
    assert d == {"want": 0.2, "seen": 0.18, "drive_u": 21.4, "drive": 21, "w_want": 0.5, "gyro": 0.45,
                 "turn_u": 30.2, "turn": 30, "jams": 0, "turn_jams": 0, "warning": ""}


def test_loop_json_without_a_measure_has_seen_null():
    d = _json.loads(loop_json(0.2, float("nan"), 0.0, 0, 0.0, None, 0.0, 0, warning="no lidar odometry"))
    assert d["seen"] is None and d["gyro"] is None and d["warning"] == "no lidar odometry"


def test_the_bridge_publishes_foot_loop_with_the_journal_line():   # wiring, read as text
    from pathlib import Path
    src = Path(__file__).parents[1].joinpath("r2_shadow_bridge/mega_bridge_node.py").read_text(encoding="utf-8")
    assert '"/foot/loop"' in src
    block = src[src.index("if self.auto_on and now - self.loop_log_t >= 0.2"):]
    assert "self.pub_loop.publish(" in block[:1200]
    assert "_publish_loop_warning(" in src[src.index("def _loop_log"):src.index("def _stop_sound")]


def test_one_scan_matched_off_in_a_curve_is_no_runaway_and_a_real_one_still_is():
    def run(v, jump):
        w, x, hit = SpeedWatch(), 0.0, None
        for k in range(30):
            x += v * 0.1 + (jump if k == 15 else 0.0)
            w.pose(k * 0.1, x, 0.0, 0.0)
            if w.runaway(k * 0.1, 0.3) and hit is None:
                hit = k
        return hit
    assert run(0.36, 0.09) is None          # 2026-12-31: a 9 cm jump of the lidar's odometry stopped R2
    assert run(0.6, 0.0) is not None and run(0.6, 0.0) <= 8


def test_creep_hold_only_brakes_the_creep_of_a_turn_on_the_spot():
    from r2_shadow_bridge.protocol import creep_hold
    assert creep_hold(0.0, 0.5, 0.13, 8) == -5
    assert creep_hold(0.0, 0.5, 0.40, 8) == -8                      # no more than that
    assert creep_hold(0.0, 0.5, -0.10, 8) == 0 == creep_hold(0.0, 0.5, 0.02, 8)     # never backwards by itself
    assert creep_hold(0.2, 0.5, 0.40, 8) == 0 == creep_hold(0.0, 0.0, 0.40, 8)      # rolling, or not turning
    assert creep_hold(0.0, 0.5, None, 8) == 0 == creep_hold(0.0, 0.5, 0.40, 0)


from pathlib import Path as _Path


def test_the_combos_are_watched_before_they_are_sent():
    src = (_Path(__file__).parents[1] / "r2_shadow_bridge" / "mega_bridge_node.py").read_text(encoding="utf-8")
    body = src[src.index("def _send_bindings"):src.index("def _mode_sound")]
    assert body.index("bind_watch.sent(") < body.index("self._write(line)")     # the answers come while it writes


def test_padawan360_has_one_xbox_controller():
    from r2_nav.modes import COMBOS, PADAWAN_COMBOS, combos_of, parse_modes
    from r2_shadow_bridge.protocol import parse_pad_report, parse_xpad_report, xpad_line
    assert parse_xpad_report("PAD X:virtual") == "virtual"
    assert parse_xpad_report("PAD F:real D:none") is None and parse_pad_report("PAD X:real") is None
    assert xpad_line(0x800, 128, 128, 255, 1) == "ROS:PAD:X,00800,128,128,255,1\n"
    assert xpad_line(0x3FFFF, -5, 999, 0, 255) == "ROS:PAD:X,1FFFF,0,255,0,255\n"
    assert combos_of("padawan360") == PADAWAN_COMBOS and combos_of("shadow") == combos_of(None) == COMBOS
    assert not set(COMBOS) & set(PADAWAN_COMBOS)
    assert parse_modes("forward: {combo: R2_UP}")["forward"]["combo"] == "R2_UP"
