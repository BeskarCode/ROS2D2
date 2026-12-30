import pytest

from r2_nav.modes import COMBOS, MODES, ModesConfigError, bindings, load_modes, parse_modes
import os


def test_combos_list():
    assert len(COMBOS) == 61 and len(set(COMBOS)) == 61
    assert COMBOS[0] == "FOOT_PS_L2" and COMBOS[1] == "FOOT_UP" and COMBOS[-1] == "DOME_RIGHT_L2_CIRCLE"
    assert "DOME_PS_L2" not in COMBOS


def test_defaults():
    cfg = parse_modes("")
    assert set(cfg) == set(MODES)
    assert cfg["goto"]["combo"] == "FOOT_PS_L2"
    assert cfg["follow"]["sound_on"] == "S1:$12" and cfg["follow"]["max_speed"] == 0.3
    assert cfg["follow"]["color"] is None and cfg["follow"]["camera"] == "cam1"
    assert bindings(cfg) == {"FOOT_PS_L2": "goto"}


def test_shipped_file_parses():
    here = os.path.dirname(__file__)
    cfg = load_modes(os.path.join(here, "..", "config", "modes.yaml"))
    assert bindings(cfg) == {"FOOT_PS_L2": "goto"}


def test_bad_combo():
    with pytest.raises(ModesConfigError, match="combo"):
        parse_modes("patrol: {combo: FOOT_BANANA}")


def test_duplicate_combo():
    with pytest.raises(ModesConfigError, match="combo"):
        parse_modes("forward: {combo: FOOT_UP}\npatrol: {combo: FOOT_UP}")
    with pytest.raises(ModesConfigError, match="combo"):
        parse_modes("forward: {combo: FOOT_PS_L2}")  # goto keeps its default


def test_dome_ps_l2_refused():
    with pytest.raises(ModesConfigError, match="DOME_PS_L2"):
        parse_modes("patrol: {combo: DOME_PS_L2}")


def test_follow_ranges():
    with pytest.raises(ModesConfigError, match="max_speed"):
        parse_modes("follow: {max_speed: 0.9}")
    with pytest.raises(ModesConfigError, match="hue_tol"):
        parse_modes("follow: {hue_tol: 1}")
    with pytest.raises(ModesConfigError, match="color"):
        parse_modes("follow: {color: {h: 200, s: 1, v: 1}}")
    assert parse_modes("follow: {color: {h: 100, s: 200, v: 90}}")["follow"]["color"] == {"h": 100, "s": 200, "v": 90}


def test_bad_sound_and_unknown_keys():
    with pytest.raises(ModesConfigError, match="sound_on"):
        parse_modes("follow: {sound_on: 'rm -rf'}")
    with pytest.raises(ModesConfigError, match="bogus"):
        parse_modes("bogus: {}")
    with pytest.raises(ModesConfigError, match="nope"):
        parse_modes("patrol: {nope: 1}")


def test_bindings_skip_null():
    cfg = parse_modes("goto: {combo: null}\nforward: {combo: DOME_UP_L1}")
    assert bindings(cfg) == {"DOME_UP_L1": "forward"}


def test_user_file_wins(tmp_path, monkeypatch):
    from r2_nav import modes
    user = tmp_path / "modes.yaml"
    monkeypatch.setattr(modes, "USER_MODES", str(user))
    assert modes.modes_path("/etc/x.yaml") == "/etc/x.yaml"
    user.write_text("")
    assert modes.modes_path("/etc/x.yaml") == str(user)


def test_nav_mode_the_navigator_runs():
    from r2_nav.modes import nav_mode
    assert nav_mode(None) == "goto"                 # an old bridge: as before
    assert [nav_mode(m) for m in ("goto", "forward", "patrol")] == ["goto", "forward", "patrol"]
    assert nav_mode("") == "goto"                   # off: the navigator still reports (manual)
    assert nav_mode("follow") is None


def test_free_roam_mode():
    from r2_nav.modes import NAV_MODES, WANDER_MODES, nav_mode
    assert MODES[-4:-1] == ("free", "come", "gestures")   # the firmware's order: MODE_FREE, MODE_COME, MODE_GESTURES
    assert parse_modes("")["free"]["combo"] is None  # no combo by default
    assert bindings(parse_modes("free: {combo: FOOT_UP_PS}")) == {"FOOT_PS_L2": "goto", "FOOT_UP_PS": "free"}
    assert nav_mode("free") == "free" and "free" in NAV_MODES
    assert WANDER_MODES == ("patrol", "free")


def test_come_mode():
    from r2_nav.modes import COME_RANGES, drives_in, nav_mode
    assert MODES[-3] == "come"                       # after free, like the firmware's MODE_COME
    cfg = parse_modes("")
    c = cfg["come"]
    assert c["combo"] is None and c["distance"] == 1.0 and c["camera"] == "cam1"
    assert (c["stare_s"], c["cooldown_s"], c["max_call_m"]) == (2.5, 5, 4.0)
    assert (c["max_speed"], c["search_s"], c["still_frac"], c["frontal_tol"]) == (0.3, 5, 0.04, 0.25)
    assert (c["sound_on"], c["sound_off"], c["sound_lost"]) == ("S1:$12", "S1:$13", "S1:$22")
    assert (c["sound_called"], c["sound_arrived"]) == ("S1:$12", "S1:$13")
    assert COME_RANGES["stare_s"] == (1, 6) and COME_RANGES["distance"] == (0.6, 2.5)
    assert bindings(parse_modes("come: {combo: FOOT_UP_PS}")) == {"FOOT_PS_L2": "goto", "FOOT_UP_PS": "come"}
    assert nav_mode("come") is None                  # the follow node drives it, not the navigator
    assert drives_in("come", "follow") and drives_in("follow", "follow")
    assert not drives_in("come", "goto") and not drives_in("goto", "follow")


@pytest.mark.parametrize("key,bad", [("stare_s", 0.5), ("stare_s", 7), ("cooldown_s", 31), ("max_call_m", 0.5),
                                      ("distance", 0.5), ("distance", 2.6), ("max_speed", 0.4),
                                      ("search_s", 21), ("still_frac", 0.2), ("frontal_tol", 0.6)])
def test_come_out_of_range_names_the_key(key, bad):
    with pytest.raises(ModesConfigError, match=f"come.{key}"):
        parse_modes(f"come: {{{key}: {bad}}}")


def test_come_sounds_are_validated():
    for k in ("sound_called", "sound_arrived"):
        with pytest.raises(ModesConfigError, match=f"come.{k}"):
            parse_modes(f"come: {{{k}: nope}}")
    with pytest.raises(ModesConfigError, match="come.camera"):
        parse_modes("come: {camera: ''}")


def test_modes_does_not_load_numpy():
    # NAV-17: the fake Mega imports modes.py; numpy (~20 MB) is not needed for its sound check
    import subprocess
    import sys
    code = "import sys, r2_nav.modes; print('numpy' in sys.modules)"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "False"


def test_gestures_defaults():
    from r2_nav.modes import GESTURES
    g = parse_modes("")["gestures"]
    assert MODES[-2] == "gestures"
    assert GESTURES == ("one", "two", "three", "four", "five", "like", "dislike", "ok", "call")
    assert g["map"] == {"call": "come"} and g["hold_s"] == 0.7 and g["cooldown_s"] == 2.0
    assert g["combo"] is None and g["sound_recognized"] == "" and g["camera"] == "cam1"


def test_unknown_gesture_refused():
    with pytest.raises(ModesConfigError, match="gestures.map.wave"):
        parse_modes("gestures: {map: {wave: come}}")
    with pytest.raises(ModesConfigError, match="no_gesture"):
        parse_modes("gestures: {map: {no_gesture: come}}")


def test_actions_parsed():
    from r2_nav.modes import parse_action
    assert parse_action("combo:FOOT_UP") == ("combo", "FOOT_UP")
    assert parse_action("md:S1:$12") == ("md", "S1:$12")
    assert parse_action("come") == ("come", None)
    assert parse_action("none") == ("none", None)
    for bad in ("combo:NOPE", "combo:DOME_PS_L2", "md:", "md:a\nb", "dance", 3):
        with pytest.raises(ModesConfigError):
            parse_action(bad)
    cfg = parse_modes("gestures: {map: {like: 'md:S1:$12', ok: 'combo:DOME_UP', two: none}}")
    assert cfg["gestures"]["map"] == {"like": "md:S1:$12", "ok": "combo:DOME_UP", "two": "none"}


def test_combo_of_a_moving_mode_refused():
    text = "forward: {combo: FOOT_UP_CROSS}\ngestures: {map: {ok: 'combo:FOOT_UP_CROSS'}}"
    with pytest.raises(ModesConfigError, match="gestures.map.ok.*forward"):
        parse_modes(text)
    with pytest.raises(ModesConfigError, match="goto"):            # the default FOOT_PS_L2 -> goto
        parse_modes("gestures: {map: {ok: 'combo:FOOT_PS_L2'}}")
    # its own combo would switch gestures off
    with pytest.raises(ModesConfigError, match="gestures.map.ok.*own"):
        parse_modes("gestures: {combo: DOME_UP_L1, map: {ok: 'combo:DOME_UP_L1'}}")


def test_gestures_ranges():
    with pytest.raises(ModesConfigError, match="gestures.hold_s"):
        parse_modes("gestures: {hold_s: 5}")
    with pytest.raises(ModesConfigError, match="gestures.cooldown_s"):
        parse_modes("gestures: {cooldown_s: -1}")
    with pytest.raises(ModesConfigError, match="gestures.sound_recognized"):
        parse_modes("gestures: {sound_recognized: hello}")


def test_follow_node_drives_gestures():
    from r2_nav.modes import drives_in, nav_mode
    assert drives_in("gestures", "follow") and not drives_in("gestures", "goto")
    assert nav_mode("gestures") is None


def test_md_action_must_pass_the_bridge():
    """Final review: the Mega bridge passes only MD:, S1: and S3: commands; anything else would show
    as done and do nothing."""
    from r2_nav.modes import parse_action
    assert parse_action("md:MD:$PS1") == ("md", "MD:$PS1")
    assert parse_action("md:S3:x") == ("md", "S3:x")
    with pytest.raises(ModesConfigError, match="MD:, S1: or S3:"):
        parse_action("md::SE01")


def test_explore_mode_is_the_last_and_runs_as_goto():
    from r2_nav.modes import NAV_MODES, WANDER_MODES, drives_in, nav_mode
    assert MODES[-1] == "explore" and parse_modes("")["explore"]["combo"] is None
    assert bindings(parse_modes("explore: {combo: FOOT_UP_PS}"))["FOOT_UP_PS"] == "explore"
    assert nav_mode("explore") == "goto" and "explore" not in NAV_MODES + WANDER_MODES
    assert not drives_in("explore", "follow")


def test_a_click_does_not_mix_with_the_explore_goals():
    from r2_nav.modes import goal_wanted, leaves_explore
    assert goal_wanted("explore", "/explore/goal") and not goal_wanted("explore", "/nav/goal")
    for mode in ("goto", "patrol", "", None):
        assert goal_wanted(mode, "/nav/goal") and not goal_wanted(mode, "/explore/goal")
    assert leaves_explore("explore", "goto") and leaves_explore("goto", "explore") and leaves_explore(None, "explore")
    assert not leaves_explore("explore", "explore") and not leaves_explore("goto", "patrol")
