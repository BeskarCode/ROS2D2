# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The Pi's clock set from the browser (the droid's Pi has no internet and no RTC)."""
from r2_web.clock_api import NOT_INSTALLED, TOLERANCE_S, ClockJob


def job(pi_now=1_780_000_000.0, auto=False, answers=((0, ""),)):
    calls = []
    it = iter(answers)

    def run(args):
        calls.append(args)
        return next(it)
    return ClockJob(run=run, now=lambda: pi_now, autonomous=lambda: auto), calls


def test_a_clock_within_a_minute_is_left_alone():
    j, calls = job()
    code, body = j.request(1_780_000_000.0 + TOLERANCE_S - 1)
    assert code == 200 and body["changed"] is False and calls == []


def test_a_clock_months_behind_is_set_to_the_browsers_second():
    j, calls = job(pi_now=1_773_000_000.0)
    code, body = j.request(1_789_570_948.6)
    assert code == 200 and body["changed"] is True
    assert calls == [("set", "1789570949")]
    assert round(body["off_s"]) == 1_789_570_949 - 1_773_000_000


def test_not_while_an_automatic_mode_drives():
    j, calls = job(pi_now=1_773_000_000.0, auto=True)
    code, body = j.request(1_789_570_948.0)
    assert code == 409 and "automatic mode" in body["error"] and calls == []


def test_without_the_sudo_rule_it_says_how_to_install_it():
    j, _ = job(pi_now=1_773_000_000.0, answers=((1, "sudo: a password is required"),))
    code, body = j.request(1_789_570_948.0)
    assert code == 409 and body["error"] == NOT_INSTALLED


def test_bad_times_are_refused():
    for t in (None, "1789570948", float("nan"), float("inf"), 1_000.0, True):
        j, calls = job()
        code, _ = j.request(t)
        assert code == 400 and calls == []
