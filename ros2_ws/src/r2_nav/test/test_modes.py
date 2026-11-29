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
    assert MODES[-2:] == ("free", "come")            # in the firmware's order: MODE_FREE, MODE_COME
    assert parse_modes("")["free"]["combo"] is None  # no combo by default
    assert bindings(parse_modes("free: {combo: FOOT_UP_PS}")) == {"FOOT_PS_L2": "goto", "FOOT_UP_PS": "free"}
    assert nav_mode("free") == "free" and "free" in NAV_MODES
    assert WANDER_MODES == ("patrol", "free")


def test_come_mode():
    from r2_nav.modes import COME_RANGES, drives_in, nav_mode
    assert MODES[-1] == "come"                       # after free, like the firmware's MODE_COME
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
