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


# --- the map switch (slam:= and map:= in R2D2_ARGS) ---
from r2_web.mode_api import NO_RF2O, OLD_SUDOERS, SWITCHING, SlamJob, Switch, slam_of  # noqa: E402


class SlamBench:
    def __init__(self, text='R2D2_ARGS="sim:=true"\n', driving=False, check=(0, ""), slam_check=(0, ""),
                 has_rf2o=True, maps=("casa",), apply=(0, ""), switch=None):
        self.calls, self.later_calls = [], []
        self.check, self.slam_check, self.apply = check, slam_check, apply
        self.job = SlamJob(run=self.run, read=lambda: text, autonomous=lambda: driving, later=self.later,
                           has_rf2o=has_rf2o, maps=lambda: list(maps), switch=switch)

    def run(self, args):
        self.calls.append(args)
        if args == ("check",):
            return self.check
        return self.slam_check if args == ("slam-check",) else self.apply

    def later(self, delay, fn):
        self.later_calls.append((delay, fn))


def test_slam_of_reads_the_args():
    assert slam_of('R2D2_ARGS="sim:=true slam:=localize map:=casa"') == {"slam": "localize", "map": "casa"}
    assert slam_of('R2D2_ARGS="slam:=mapping"') == {"slam": "mapping", "map": ""}
    assert slam_of('R2D2_ARGS="slam:=mapping map:=casa"') == {"slam": "mapping", "map": ""}
    assert slam_of('R2D2_ARGS="slam:=bogus"') == {"slam": "off", "map": ""}
    assert slam_of("") == {"slam": "off", "map": ""}


def test_get_slam_says_the_mode_and_the_saved_maps():
    b = SlamBench('R2D2_ARGS="slam:=localize map:=casa"\n', maps=("casa", "garaje"))
    assert b.job.get() == (200, {"slam": "localize", "map": "casa", "maps": ["casa", "garaje"]})


def test_set_slam_refuses_while_driving():
    b = SlamBench(driving=True)
    assert b.job.request("mapping", "") == (409, {"error": DRIVING})
    assert b.calls == [] and b.later_calls == []


def test_set_slam_refuses_a_bad_mode_or_name():
    for slam in ("on", None, "", ["mapping"]):
        assert SlamBench().job.request(slam, "")[0] == 400
    for name in ("../etc", "", "Casa", "-x", "a b", "x" * 33, None, 3):
        b = SlamBench()
        assert b.job.request("localize", name)[0] == 400, name
        assert b.calls == []


def test_localize_runs_the_helper_with_the_name_after_answering():
    b = SlamBench()
    assert b.job.request("localize", "casa") == (200, {"ok": True, "slam": "localize", "map": "casa"})
    assert b.later_calls[0][0] == DELAY_S
    b.later_calls[0][1]()
    assert b.calls == [("check",), ("slam-check",), ("slam-localize", "casa")]


def test_mapping_and_off_run_their_verb():
    b = SlamBench()
    assert b.job.request("mapping", "")[0] == 200
    b.later_calls[0][1]()
    assert b.calls[-1] == ("slam-mapping",)
    b = SlamBench('R2D2_ARGS="slam:=mapping"\n')
    assert b.job.request("off", "")[0] == 200
    b.later_calls[0][1]()
    assert b.calls[-1] == ("slam-off",)


def test_already_so_nothing_restarts():
    b = SlamBench('R2D2_ARGS="slam:=localize map:=casa"\n')
    assert b.job.request("localize", "casa") == (200, {"ok": True, "slam": "localize", "map": "casa", "unchanged": True})
    assert b.calls == [] and b.later_calls == []
    assert SlamBench().job.request("off", "")[1].get("unchanged") is True


def test_set_slam_not_installed():
    b = SlamBench(check=(1, "sudo: a password is required"))
    assert b.job.request("mapping", "") == (409, {"error": NOT_INSTALLED})
    assert b.later_calls == []


def test_an_old_sudoers_rule_says_install_again():
    b = SlamBench(slam_check=(1, "sudo: a password is required"))
    assert b.job.request("mapping", "") == (409, {"error": OLD_SUDOERS})
    assert b.later_calls == []


def test_mapping_without_rf2o_warns():
    code, out = SlamBench(has_rf2o=False).job.request("mapping", "")
    assert code == 200 and out["warning"] == NO_RF2O
    assert "warning" not in SlamBench().job.request("mapping", "")[1]


def test_a_failed_switch_frees_the_next_one_and_says_why():
    b = SlamBench(apply=(1, "r2-mode: cannot write /etc/default/r2d2"))
    assert b.job.request("mapping", "")[0] == 200
    assert b.job.request("off", "") == (409, {"error": SWITCHING})     # while it runs
    b.later_calls[0][1]()
    assert b.job.get()[1]["error"] == "r2-mode: cannot write /etc/default/r2d2"
    b.apply = (0, "")
    assert b.job.request("mapping", "")[0] == 200                     # not stuck at 409
    assert "error" not in b.job.get()[1]
    b.later_calls[1][1]()
    assert b.job.request("off", "") == (409, {"error": SWITCHING})     # succeeded: ROS2D2 restarts


def test_a_failed_mode_switch_frees_the_next_one():
    b = Bench()
    b.check = (0, "")
    b.job.run = lambda arg: (b.calls.append(arg), (1, "") if arg == "sim" else (0, ""))[1]
    assert b.job.request("sim")[0] == 200
    b.later_calls[0][1]()
    assert b.job.get()[1]["error"] == "r2-mode exited with 1"
    assert b.job.request("sim")[0] == 200


def test_mode_and_map_switch_one_at_a_time():
    switch = Switch()
    mode = Bench()
    mode.job = ModeJob(run=mode.run, read=lambda: mode.text, later=mode.later, switch=switch)
    slam = SlamBench(switch=switch)
    assert mode.job.request("sim")[0] == 200
    assert slam.job.request("mapping", "") == (409, {"error": SWITCHING})
    assert slam.later_calls == []
    switch2 = Switch()
    slam2, mode2 = SlamBench(switch=switch2), Bench()
    mode2.job = ModeJob(run=mode2.run, read=lambda: mode2.text, later=mode2.later, switch=switch2)
    assert slam2.job.request("mapping", "")[0] == 200
    assert mode2.job.request("sim") == (409, {"error": SWITCHING})


def test_localize_on_a_map_that_is_not_saved_is_refused():          # S11 M5
    b = SlamBench(maps=("casa",))
    assert b.job.request("localize", "garaje") == (404, {"error": "no saved map garaje"})
    assert b.calls == [] and b.later_calls == []


def test_each_switch_reports_only_its_own_failure():                 # S11 M6
    switch = Switch()
    mode = Bench()
    mode.job = ModeJob(run=lambda arg: (1, "r2-mode: sim failed") if arg == "sim" else (0, ""),
                       read=lambda: mode.text, later=mode.later, switch=switch)
    slam = SlamBench(switch=switch)
    assert mode.job.request("sim")[0] == 200
    mode.later_calls[0][1]()
    assert mode.job.get()[1]["error"] == "r2-mode: sim failed"
    assert "error" not in slam.job.get()[1]                           # not a map switch failure
    switch2 = Switch()
    slam2, mode2 = SlamBench(switch=switch2, apply=(1, "r2-mode: map failed")), Bench()
    mode2.job = ModeJob(run=mode2.run, read=lambda: mode2.text, later=mode2.later, switch=switch2)
    assert slam2.job.request("mapping", "")[0] == 200
    slam2.later_calls[0][1]()
    assert slam2.job.get()[1]["error"] == "r2-mode: map failed"
    assert "error" not in mode2.job.get()[1]
