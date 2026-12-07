# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import json
import math

from r2_sensors.range_summary import RangeSummary, publish_if_due


class Pub:
    def __init__(self, subs):
        self.subs, self.sent = subs, []

    def get_subscription_count(self):
        return self.subs

    def publish(self, m):
        self.sent.append(m)


def test_newest_reading_of_each_inf_as_null_old_ones_left_out():
    s = RangeSummary()
    s.put("tof_front", 0.5, 9.0)
    s.put("tof_front", 0.4321, 10.0)
    s.put("sonar_left", math.inf, 10.0)
    s.put("tof_floor", 0.1, 8.5)           # 1.5 s old: gone quiet
    assert json.loads(s.json(10.0, wall=1796650000.5)) == {"tof_front": 0.432, "sonar_left": None,
                                                           "_stamp": 1796650000.5}


def test_stamped_with_the_wall_clock_so_the_console_can_tell_late_from_current():
    s = RangeSummary()
    assert "_stamp" in json.loads(s.json(1.0))                # Pi wall clock by default


def test_ten_a_second_at_most():
    s = RangeSummary()
    assert s.due(0.0)
    s.json(0.0)
    assert not s.due(0.05)
    assert s.due(0.1)


def test_only_while_somebody_listens():
    s = RangeSummary()
    s.put("tof_front", 0.4, 1.0)
    nobody, someone = Pub(0), Pub(1)
    assert not publish_if_due(s, nobody, 1.0, str) and nobody.sent == []
    assert publish_if_due(s, someone, 1.0, str) and len(someone.sent) == 1
    assert not publish_if_due(s, someone, 1.05, str)          # not due yet
