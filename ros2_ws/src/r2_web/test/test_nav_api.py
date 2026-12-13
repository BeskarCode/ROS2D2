# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import json
import os

from r2_web.nav_api import nav_payload, save_nav

GOOD = "max_speed: 0.3\n"
BAD = "max_speed: 9\n"


def files(tmp_path):
    default = tmp_path / "pkg.yaml"
    default.write_text("", encoding="utf-8")
    return str(default), str(tmp_path / "user" / "nav.yaml")


def test_package_file_when_nothing_saved(tmp_path):
    default, user = files(tmp_path)
    p = nav_payload(default, user)
    assert p["saved"] is False and p["file"] == default and p["error"] is None
    assert p["nav"]["max_turn_deg"] == 15


def test_saved_file_wins(tmp_path):
    default, user = files(tmp_path)
    assert save_nav(GOOD, user)[0] == 200
    p = nav_payload(default, user)
    assert p["saved"] is True and p["nav"]["max_speed"] == 0.3


def test_broken_saved_file_is_reported(tmp_path):
    default, user = files(tmp_path)
    os.makedirs(os.path.dirname(user))
    with open(user, "w", encoding="utf-8") as f:
        f.write(BAD)
    p = nav_payload(default, user)
    assert p["nav"] == {} and "max_speed" in p["error"]


def test_bad_save_keeps_the_old_file(tmp_path):
    _, user = files(tmp_path)
    save_nav(GOOD, user)
    code, body = save_nav(BAD, user)
    assert code == 400 and body["error"].startswith("not saved: max_speed")
    with open(user, encoding="utf-8") as f:
        assert f.read() == GOOD


def test_save_is_atomic(tmp_path):
    _, user = files(tmp_path)
    save_nav(GOOD, user)
    assert os.listdir(os.path.dirname(user)) == ["nav.yaml"]


def test_save_refuses_non_text(tmp_path):
    _, user = files(tmp_path)
    assert save_nav(123, user)[0] == 400


def test_payload_carries_the_package_defaults(tmp_path):
    default = tmp_path / "pkg.yaml"
    default.write_text("max_speed: 0.3\n", encoding="utf-8")
    user = tmp_path / "user" / "nav.yaml"
    assert save_nav("max_speed: 0.2\nsearch_turn: 0.9\n", str(user))[0] == 200
    p = nav_payload(str(default), str(user))
    assert p["nav"]["max_speed"] == 0.2 and p["nav"]["search_turn"] == 0.9      # the user's
    assert p["defaults"]["max_speed"] == 0.3 and p["defaults"]["search_turn"] == 0.5   # the package's


def test_the_form_writes_a_valid_wander_block():
    # The same file navsettings.test.mjs checks toNavYaml() against
    from r2_nav.nav_core import parse_nav
    with open(os.path.join(os.path.dirname(__file__), "fixtures", "nav_from_form.yaml"), encoding="utf-8") as f:
        w = parse_nav(f.read())["wander"]
    assert w["radius"] == 3.5 and w["turn_every_s"] == [5, 12] and w["idle_sounds"] == ["S1:$15", "S1:$16"]
    assert w["hello"] == "S1:$12" and w["max_speed"] == 0.15


def test_the_defaults_fixture_is_parse_nav():
    # navsettings.test.mjs builds its settings from this file: a DEFAULTS key added without it fails here
    from r2_nav.nav_core import parse_nav
    with open(os.path.join(os.path.dirname(__file__), "fixtures", "nav_defaults.json"), encoding="utf-8") as f:
        assert json.load(f) == parse_nav("")
