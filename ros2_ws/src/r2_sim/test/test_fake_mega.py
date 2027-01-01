import io

import pytest

from r2_sim import fake_mega as fm


class Port:
    def __init__(self):
        self.out = []

    def write(self, data):
        self.out.append(data.decode())


@pytest.fixture
def mega():
    fm.ser, fm.log = Port(), io.StringIO()
    fm.auto_on, fm.reason, fm.mode = False, "boot", ""
    fm.firmware, fm.pads_said, fm.xbox = "shadow", None, 0
    fm.reset_bindings()
    return fm


def said(m):
    out, m.ser.out = [x.strip() for x in m.ser.out], []
    return out


def test_default_button_is_goto(mega):
    mega.on_control("button")
    assert said(mega) == ["AUTO ON goto"]
    mega.on_control("button")
    assert said(mega) == ["AUTO OFF button"]


def test_bind_and_combo_press_semantics(mega):
    mega.on_line("ROS:BIND:CLEAR")
    mega.on_line("ROS:BIND:FOOT_UP,follow")
    mega.on_line("ROS:BIND:DOME_UP_L1,patrol")
    assert said(mega) == ["BIND CLEAR", "BIND OK FOOT_UP follow", "BIND OK DOME_UP_L1 patrol"]
    mega.on_control("button")                      # FOOT_PS_L2 is unbound now
    mega.on_control("combo FOOT_DOWN")             # unbound combo
    assert said(mega) == []
    mega.on_control("combo FOOT_UP")
    mega.on_control("combo DOME_UP_L1")            # other mode: switches
    mega.on_control("combo DOME_UP_L1")            # same mode: off
    assert said(mega) == ["AUTO ON follow", "AUTO ON patrol", "AUTO OFF button"]


def test_bind_errors_and_reset(mega):
    mega.on_line("ROS:BIND:NOPE,goto")
    mega.on_line("ROS:BIND:DOME_PS_L2,goto")
    mega.on_line("ROS:BIND:FOOT_UP,fly")
    assert said(mega) == ["ERR unknown combo", "ERR unknown combo", "ERR unknown mode"]
    mega.on_line("ROS:BIND:CLEAR")
    for c in fm.combos_of("shadow")[1:9]:
        mega.on_line(f"ROS:BIND:{c},goto")
    said(mega)
    mega.on_line(f"ROS:BIND:{fm.combos_of("shadow")[9]},goto")
    assert said(mega) == ["ERR BIND FULL"]
    mega.on_line(f"ROS:BIND:{fm.combos_of("shadow")[1]},none")
    assert said(mega) == [f"BIND OK {fm.combos_of("shadow")[1]} none"]
    mega.on_line("ROS:BIND:RESET")
    assert said(mega) == ["BIND RESET"]
    mega.on_control("button")
    assert said(mega) == ["AUTO ON goto"]


def test_state_query_and_reset_word(mega):
    mega.on_line("ROS:AUTO:?")
    assert said(mega) == ["AUTO OFF boot"]
    mega.on_line("ROS:BIND:CLEAR")
    mega.on_control("reset")
    said(mega)
    mega.on_control("button")
    assert said(mega) == ["AUTO ON goto"]


def test_control_mode_word(mega):
    mega.on_control("mode forward")                # off -> on with that mode, no combo needed
    mega.on_control("mode patrol")                 # another mode: switches
    mega.on_control("mode patrol")                 # the same: off
    mega.on_control("mode dance")                  # unknown: nothing
    assert said(mega) == ["AUTO ON forward", "AUTO ON patrol", "AUTO OFF button"]


def test_the_log_rolls_over_and_never_grows_without_end(tmp_path):
    # NAV-12: past its size it starts again; the previous one stays as <log>.1
    path = str(tmp_path / "mega.log")
    log = fm.CappedLog(path, max_bytes=100)
    for i in range(50):
        log.write(f"line {i:03d}\n")
    import os
    assert os.path.getsize(path) <= 100 + 9 and os.path.getsize(path + ".1") <= 100 + 9
    assert "line 049" in open(path).read()


def test_gestures_mode_binds_like_the_firmware(mega):
    mega.on_line("ROS:BIND:DOME_UP_L1,gestures")
    assert said(mega) == ["BIND OK DOME_UP_L1 gestures"]


def test_padawan360_one_controller_and_its_combinations(mega):
    mega.on_line("ROS:PAD:?")
    assert said(mega) == ["PAD F:none D:none"]
    mega.on_control("padawan")
    assert said(mega)[0] == "AUTO OFF boot"
    mega.on_line("ROS:PAD:?")
    mega.on_line("ROS:BIND:FOOT_UP,goto")
    mega.on_line("ROS:BIND:R2_UP,forward")
    mega.on_line("ROS:PAD:X,00100,128,128,128,128")        # R2 down, then R2 and up
    mega.on_line("ROS:PAD:X,00101,128,128,128,128")
    mega.on_line("ROS:PAD:X,00101,128,128,128,128")        # still held: once
    assert said(mega) == ["PAD X:none", "ERR unknown combo", "BIND OK R2_UP forward", "PAD X:virtual", "AUTO ON forward"]
