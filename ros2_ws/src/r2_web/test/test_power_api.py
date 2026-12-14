# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
from r2_web.power_api import DRIVING, NOT_INSTALLED, PowerJob


class Bench:
    def __init__(self, driving=False, check=(0, "")):
        self.calls, self.later_calls, self.stops = [], [], 0
        self.check = check
        self.job = PowerJob(run=self.run, autonomous=lambda: driving, stop_motor=self.stop, later=self.later)

    def run(self, arg):
        self.calls.append(arg)
        return self.check if arg == "check" else (0, "")

    def stop(self):
        self.stops += 1

    def later(self, delay, fn):
        self.later_calls.append((delay, fn))


def test_poweroff_ok():
    b = Bench()
    assert b.job.request("poweroff") == (200, {"ok": True, "action": "poweroff"})
    assert b.stops == 1 and len(b.later_calls) == 1 and b.later_calls[0][0] == 1.0
    b.later_calls[0][1]()
    assert b.calls == ["check", "poweroff"]


def test_reboot_ok():
    b = Bench()
    assert b.job.request("reboot")[0] == 200
    b.later_calls[0][1]()
    assert b.calls[-1] == "reboot"


def test_bad_action():
    for a in ("halt", None, "", ["poweroff"]):
        b = Bench()
        code, body = b.job.request(a)
        assert code == 400 and "poweroff or reboot" in body["error"]
        assert b.later_calls == [] and b.stops == 0


def test_refused_while_driving():
    b = Bench(driving=True)
    assert b.job.request("poweroff") == (409, {"error": DRIVING})
    assert b.stops == 0 and b.later_calls == []


def test_not_installed():
    b = Bench(check=(1, "sudo: a password is required"))
    assert b.job.request("poweroff") == (409, {"error": NOT_INSTALLED})
    assert b.later_calls == [] and b.stops == 0


def test_helper_error_is_passed_on():
    b = Bench(check=(1, "r2-power: something odd"))
    assert b.job.request("reboot") == (409, {"error": "r2-power: something odd"})


def test_second_request_refused():
    b = Bench()
    assert b.job.request("poweroff")[0] == 200
    assert b.job.request("reboot") == (409, {"error": "already shutting down"})
    assert len(b.later_calls) == 1


def test_runs_after_answer():
    b = Bench()
    b.job.request("poweroff")
    assert "poweroff" not in b.calls
    b.later_calls[0][1]()
    assert "poweroff" in b.calls


def test_run_helper_takes_one_argument_or_several(monkeypatch):
    import subprocess
    from r2_web import power_api
    seen = []

    def fake_run(argv, **kw):
        seen.append(argv)
        return subprocess.CompletedProcess(argv, 0, stdout="ok\n", stderr="")
    monkeypatch.setattr(power_api.subprocess, "run", fake_run)
    assert power_api.run_helper("check", helper="/h") == (0, "ok")
    assert power_api.run_helper(("slam-localize", "casa"), helper="/h") == (0, "ok")
    assert seen == [["sudo", "-n", "/h", "check"], ["sudo", "-n", "/h", "slam-localize", "casa"]]
