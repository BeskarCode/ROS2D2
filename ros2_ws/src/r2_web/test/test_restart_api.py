# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
from r2_web.mode_api import DRIVING
from r2_web.restart_api import DELAY_S, RestartJob


class Bench:
    def __init__(self, driving=False):
        self.runs, self.later_calls = 0, []
        self.job = RestartJob(run=self.run, autonomous=lambda: driving, later=self.later)

    def run(self):
        self.runs += 1

    def later(self, delay, fn):
        self.later_calls.append((delay, fn))


def test_restart_answers_first_then_restarts():
    b = Bench()
    assert b.job.request() == (200, {"ok": True})
    assert b.later_calls[0][0] == DELAY_S == 0.5 and b.runs == 0
    b.later_calls[0][1]()
    assert b.runs == 1


def test_refused_while_an_automatic_mode_drives():
    b = Bench(driving=True)
    assert b.job.request() == (409, {"error": DRIVING})
    assert b.later_calls == [] and b.runs == 0
