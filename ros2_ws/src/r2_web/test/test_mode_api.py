# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
from r2_web.mode_api import DRIVING, NOT_INSTALLED, ModeJob, args_of, mode_of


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
