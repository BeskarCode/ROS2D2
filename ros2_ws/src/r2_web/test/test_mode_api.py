# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
from r2_web.mode_api import DELAY_S, DRIVING, NOT_INSTALLED, ModeJob, args_of, mode_of


def test_the_mode_from_the_service_settings():
    assert mode_of('R2D2_ARGS=""\n') == "real"
    assert mode_of('R2D2_ARGS="sim:=true"\n') == "sim"
    assert mode_of('# comment\nR2D2_ARGS="lidar:=sim sim:=True pico:=false"\n') == "sim"
    assert mode_of('R2D2_ARGS="sim:=false"\n') == "real"
    assert mode_of("") == "real"                                  # no file: the droid
    assert args_of('R2D2_ARGS=lidar:=sim\nR2D2_ARGS="pico:=false"\n') == ["pico:=false"]   # the last one counts


class Bench:
    def __init__(self, text='R2D2_ARGS=""\n', driving=False, check=(0, "")):
        self.calls, self.later_calls, self.check, self.text = [], [], check, text
        self.job = ModeJob(run=self.run, read=lambda: self.text, autonomous=lambda: driving, later=self.later)

    def run(self, arg):
        self.calls.append(arg)
        return self.check if arg == "check" else (0, "")

    def later(self, delay, fn):
        self.later_calls.append((delay, fn))


def test_get_says_the_mode_now():
    assert Bench('R2D2_ARGS="sim:=true"\n').job.get() == (200, {"mode": "sim", "args": "sim:=true"})
    assert Bench().job.get() == (200, {"mode": "real", "args": ""})


def test_switch_to_the_simulation_answers_first_then_restarts():
    b = Bench()
    assert b.job.request("sim") == (200, {"ok": True, "mode": "sim"})
    assert len(b.later_calls) == 1 and b.calls == ["check"]
    b.later_calls[0][1]()
    assert b.calls == ["check", "sim"]


def test_back_to_the_droid():
    b = Bench('R2D2_ARGS="sim:=true"\n')
    assert b.job.request("real")[0] == 200
    b.later_calls[0][1]()
    assert b.calls[-1] == "real"


def test_already_in_that_mode_nothing_restarts():
    b = Bench('R2D2_ARGS="sim:=true"\n')
    assert b.job.request("sim") == (200, {"ok": True, "mode": "sim", "unchanged": True})
    assert b.later_calls == [] and b.calls == []


def test_bad_mode():
    for m in ("simulation", None, "", ["sim"]):
        code, body = Bench().job.request(m)
        assert code == 400 and "sim or real" in body["error"]


def test_not_while_an_automatic_mode_drives():
    b = Bench(driving=True)
    assert b.job.request("sim") == (409, {"error": DRIVING})
    assert b.calls == []


def test_helper_not_installed():
    b = Bench(check=(1, "sudo: a password is required"))
    assert b.job.request("sim") == (409, {"error": NOT_INSTALLED})
    assert b.later_calls == []


def test_one_switch_at_a_time():
    b = Bench()
    assert b.job.request("sim")[0] == 200
    assert b.job.request("real") == (409, {"error": "already switching: ROS2D2 is restarting"})


def test_hardware_and_mode_api_agree_on_sim():
    from r2_sensors import hardware
    for t in ('R2D2_ARGS="sim:=true"', 'R2D2_ARGS="sim:=false"', "", 'R2D2_ARGS="a" \nR2D2_ARGS="sim:=true"'):
        assert hardware.sim_mode_of(t) == (mode_of(t) == "sim"), t


# --- the map, changed with ROS2D2 running (r2_nav.map_choice) ---
import pytest  # noqa: E402

from r2_nav import map_choice  # noqa: E402
from r2_web.mode_api import NO_RF2O, SWITCHING, SlamJob, Switch  # noqa: E402


@pytest.fixture
def slam(tmp_path):
    path = str(tmp_path / "ros2d2" / "map.json")

    def make(now=("off", ""), driving=False, has_rf2o=True, maps=("casa", "garaje"), switch=None):
        map_choice.at_start(*now, path)
        return SlamJob(autonomous=lambda: driving, has_rf2o=has_rf2o, maps=lambda: list(maps), switch=switch, path=path)
    return make


def test_get_slam_says_the_mode_and_the_saved_maps(slam):
    assert slam(("localize", "casa")).get() == (200, {"slam": "localize", "map": "casa", "maps": ["casa", "garaje"]})
    job = slam()
    job.path += ".none"                                  # no file: no map
    assert job.get()[1]["slam"] == "off"


def test_the_map_changes_at_once_and_a_restart_keeps_it(slam):
    job = slam(("localize", "casa"))
    assert job.request("mapping", "") == (200, {"ok": True, "slam": "mapping", "map": ""})
    assert job.request("localize", "garaje") == (200, {"ok": True, "slam": "localize", "map": "garaje"})
    assert job.get()[1]["map"] == "garaje"
    assert map_choice.at_start("localize", "casa", job.path) == {"slam": "localize", "map": "garaje"}   # same arguments
    assert map_choice.at_start("off", "", job.path) == {"slam": "off", "map": ""}                       # new ones win
    assert job.get()[1]["slam"] == "off"


def test_no_change_of_map_while_driving(slam):
    job = slam(driving=True)
    assert job.request("mapping", "") == (409, {"error": DRIVING})
    assert job.get()[1]["slam"] == "off"


def test_a_bad_mode_or_name_is_refused(slam):
    for mode in ("on", None, "", ["mapping"]):
        assert slam().request(mode, "")[0] == 400
    for name in ("../etc", "", "Casa", "-x", "a b", "x" * 33, None, 3):
        assert slam().request("localize", name)[0] == 400, name
    assert slam().request("localize", "patio") == (404, {"error": "no saved map patio"})


def test_already_so_nothing_changes(slam):
    assert slam(("localize", "casa"), driving=True).request("localize", "casa")[1]["unchanged"] is True


def test_mapping_without_rf2o_warns(slam):
    assert slam(has_rf2o=False).request("mapping", "")[1]["warning"] == NO_RF2O
    assert "warning" not in slam().request("mapping", "")[1]


def test_a_choice_that_cannot_be_written_says_so(slam, monkeypatch):
    def full(*_a):
        raise OSError(28, "No space left on device")
    job = slam()
    monkeypatch.setattr(map_choice.os, "replace", full)
    assert job.request("mapping", "") == (500, {"error": "the map was not changed: No space left on device"})


def test_the_map_waits_for_a_mode_switch(slam):
    switch, mode = Switch(), Bench()
    mode.job = ModeJob(run=mode.run, read=lambda: mode.text, later=mode.later, switch=switch)
    assert mode.job.request("sim")[0] == 200
    assert slam(switch=switch).request("mapping", "") == (409, {"error": SWITCHING})


def test_a_failed_mode_switch_frees_the_next_one():
    b = Bench()
    b.check = (0, "")
    b.job.run = lambda arg: (b.calls.append(arg), (1, "") if arg == "sim" else (0, ""))[1]
    assert b.job.request("sim")[0] == 200
    b.later_calls[0][1]()
    assert b.job.get()[1]["error"] == "r2-mode exited with 1"
    assert b.job.request("sim")[0] == 200
