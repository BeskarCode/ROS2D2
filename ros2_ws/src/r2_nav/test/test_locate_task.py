"""The steps to place R2 on a saved map (locate_task), without ROS, and the grid saved with the map."""
import math

import numpy as np
import pytest

from r2_nav.grid_map import GridMap
from r2_nav.locate_core import Locator, Place, Result
from r2_nav.locate_task import LocateTask, compose, frame_from
from r2_nav.route_core import load_grid, save_grid

PTS = np.ones((60, 2))
HERE = (1.0, 2.0, 0.5)            # R2 in odom
SPOT = Place(4.0, -1.0, 1.2, 0.95, 0.9)


def near(a, b):
    return all(abs(x - y) < 1e-6 for x, y in zip(a[:2], b[:2])) and abs(math.remainder(a[2] - b[2], 2 * math.pi)) < 1e-6


class Rig:
    def __init__(self):
        self.k, self.t, self.odom, self.map_odom, self.ready = LocateTask(), 0.0, HERE, None, True

    def run(self, seconds=0.1, lidar=True):
        for _ in range(int(round(seconds / 0.1))):
            self.t += 0.1
            self.k.on_odom(self.t, self.odom)
            if lidar:
                self.k.on_scan(self.t, PTS, self.odom, (0.47, 0.0))
            act = self.k.step(self.t, self.ready, self.map_odom)
            if act:
                return act
        return None

    def offered(self):
        act = self.run(5)
        self.k.on_result(act[1], Result(True, 87, "", SPOT))
        return self


def test_it_looks_by_itself_once_it_stands_still_and_never_places_him_alone():
    r = Rig()
    r.ready = False
    assert r.run(3) is None and r.k.why == "the map"
    r.ready = True
    assert r.run(0.1)[0] == "search"
    r.k.on_result(r.k.job, Result(True, 99, "", SPOT))
    assert r.run(30) is None
    assert (r.k.state, r.k.placed, r.k.percent) == ("offer", False, 99)


def test_it_waits_for_him_to_stand_still_and_for_the_lidar():
    r = Rig()
    for i in range(30):
        r.odom = (i * 0.05, 0, 0)
        assert r.run(0.1) is None
    assert r.k.why == "R2 to stand still"
    r = Rig()
    assert r.run(3, lidar=False) is None and r.k.why == "the lidar"


def test_yes_moves_slam_toolbox_and_he_is_placed_only_once_it_did():
    r = Rig().offered()
    r.odom = compose(HERE, (0.4, 0.1, 0.3))                   # he moved a little since the search
    want = compose((SPOT.x, SPOT.y, SPOT.th), (0.4, 0.1, 0.3))
    assert r.k.on_command(r.t, {"op": "yes", "id": 1})
    act = r.run()
    assert act[0] == "initialpose" and near(act[1], want)
    r.map_odom = (0.0, 0.0, 0.0)                              # still where it had him
    assert r.run(1.5) is None and not r.k.placed
    r.map_odom = frame_from(compose(want, (0, 0, math.radians(15))), r.odom)     # there, but turned: asked again
    assert r.run(2)[0] == "initialpose" and not r.k.placed
    r.map_odom = frame_from(want, r.odom)
    r.run()
    assert (r.k.state, r.k.placed) == ("placed", True)


def test_slam_toolbox_that_does_nothing_is_said():
    r = Rig().offered()
    r.k.on_command(r.t, {"op": "yes", "id": 1})
    asked = sum(r.run() is not None for _ in range(120))
    assert asked == 5                                         # at 0, 2, 4, 6 and 8 s
    assert r.k.state == "offer" and "Find R2 again" in r.k.why and "slam" not in r.k.why and not r.k.placed


def test_a_yes_to_another_offer_or_with_none_is_not_used():
    r = Rig().offered()
    assert not r.k.on_command(r.t, {"op": "yes", "id": 7}) and r.k.state == "offer"
    assert not r.k.on_command(r.t, {"op": "yes"})
    r.k.on_command(r.t, {"op": "find"})
    assert not r.k.on_command(r.t, {"op": "yes", "id": 1})


def test_not_found_offers_nothing_and_a_person_marks_it():
    r = Rig()
    act = r.run(5)
    r.k.on_result(act[1], Result(False, 41, "cannot find where R2 is: another place on the map looks the same"))
    rep = r.k.report()
    assert (rep["state"], rep["percent"], rep["id"], rep["tf"], rep["placed"]) == ("not found", 41, None, None, False)
    assert r.k.on_command(r.t, {"op": "place", "pose": [3.0, 1.0, 0.0]})
    act = r.run()
    assert act[0] == "search" and act[2] == "place" and act[5] == (3.0, 1.0, 0.0)
    r.k.on_fit(act[1], Place(3.1, 1.1, 0.05, 0.9, 0.9), act[5])
    rep = r.k.report()
    assert rep["hand"] and rep["fitted"] and rep["percent"] is None
    assert near(compose(rep["tf"], r.odom), (3.1, 1.1, 0.05)) or abs(compose(rep["tf"], r.odom)[0] - 3.1) < 1e-3


def test_what_does_not_match_near_his_mark_leaves_the_mark():
    for place in (None, Place(3.5, 1.5, 0.3, 0.4, 0.4)):
        r = Rig()
        r.k.on_command(0, {"op": "place", "pose": [3, 1, 0]})
        act = r.run(5)
        r.k.on_fit(act[1], place, act[5])
        assert not r.k.offer["fitted"] and near(compose(r.k.offer["map_odom"], r.odom), (3, 1, 0))


def test_a_result_that_comes_late_is_not_used():
    r = Rig()
    old = r.run(5)[1]
    r.k.on_command(r.t, {"op": "turn"})
    r.k.on_result(old, Result(True, 99, "", SPOT))
    assert r.k.state == "turning"


@pytest.mark.parametrize("side", (1, -1))
def test_a_whole_turn_by_hand(side):
    r = Rig().offered()
    r.k.on_command(r.t, {"op": "turn"})
    act = None
    for i in range(400):
        r.odom = (HERE[0], HERE[1], HERE[2] + side * math.radians(3) * i)
        act = r.run()
        if r.k.state != "turning":
            break
    assert act is None and 115 <= i <= 125                    # 345 degrees; then it waits for him to stand still
    act = r.run(5)
    assert act[0] == "search" and act[5] is True and len(act[3]) >= 40 * 60 and len(act[4]) == len(act[3])


def test_a_turn_left_halfway_uses_what_it_saw_but_not_as_a_whole_one():
    r = Rig()
    r.k.on_command(0, {"op": "turn"})
    for i in range(40):
        r.odom = (0, 0, math.radians(3) * i)
        r.run()
    act = r.run(30)
    assert act[0] == "search" and act[5] is False
    r = Rig()
    r.k.on_command(0, {"op": "turn"})
    assert r.run(25) is None and r.k.state == "not found" and "did not turn" in r.k.why


def test_bad_orders():
    k = LocateTask()
    for cmd in (None, [], "find", {}, {"op": "x"}, {"op": "place"}, {"op": "place", "pose": [1, 2]}, {"op": "no"},
                {"op": "place", "pose": [1, 2, float("nan")]}, {"op": "place", "pose": [1, "2", True]}):
        assert not k.on_command(0, cmd)


def test_fit_puts_him_on_the_walls_near_the_mark():
    cells = np.zeros((100, 140), np.int8)
    cells[[0, -1]] = 100
    cells[:, [0, -1]] = 100
    cells[30:50, 60] = 100                                     # and something that breaks the symmetry
    loc = Locator(cells, 0.05, 0.0, 0.0)
    x, y, th = 2.0, 3.0, 0.4
    pts = []
    for a in np.radians(np.arange(-100, 100)):
        for r in np.arange(0.1, 8, 0.02):
            wx, wy = x + r * math.cos(th + a), y + r * math.sin(th + a)
            if cells[int(wy / 0.05), int(wx / 0.05)]:
                pts.append((r * math.cos(a), r * math.sin(a)))
                break
    p = loc.fit(pts, (0, 0), (2.4, 2.7, 0.7, 0.8, math.radians(30)))
    assert math.hypot(p.x - x, p.y - y) < 0.08 and abs(p.th - th) < math.radians(2) and p.match > 0.9
    assert loc.fit(pts[:5], (0, 0), (2, 3, 0, 0.8, 0.5)) is None


def test_the_grid_goes_with_the_map(tmp_path):
    d = str(tmp_path)
    g = GridMap(3, 2, 0.05, -1.0, 2.0, np.array([[-1, 0, 100], [0, 0, 50]], np.int8))
    assert load_grid("casa", d) is None and load_grid("", d) is None
    save_grid("casa", g, d)
    b = load_grid("casa", d)
    assert (b.width, b.height, b.resolution, b.origin_x, b.origin_y) == (3, 2, 0.05, -1.0, 2.0) and (b.cells == g.cells).all()
    save_grid("casa", None, d)
    assert load_grid("casa", d) is None
    (tmp_path / "casa.grid.npz").write_bytes(b"broken")
    assert load_grid("casa", d) is None


def drive(r, metres):
    for _ in range(int(metres / 0.05)):
        r.odom = compose(r.odom, (0.05, 0.0, 0.0))
        r.run(0.1)


def test_an_offer_found_before_he_drove_is_dropped_and_it_looks_again_once_he_stands():
    r = Rig().offered()
    drive(r, 0.8)
    assert r.k.state == "offer"                               # a little: still good
    drive(r, 0.4)
    assert (r.k.state, r.k.offer, r.k.why) == ("waiting", None, "R2 to stand still")
    assert not r.k.on_command(r.t, {"op": "yes", "id": 1})    # the old one cannot be said yes to
    assert r.run(4) is None                                   # a short stop in a run: not yet
    act = r.run(4)
    assert act[:3] == ("search", 2, "find") or (act[0], act[2]) == ("search", "find")
    r.k.on_result(act[1], Result(True, 90, "", SPOT))
    assert r.k.state == "offer" and r.k.offer["id"] == 2
    assert r.run(20) is None and r.k.state == "offer"


def test_there_and_back_also_counts_and_a_persons_mark_is_kept_as_a_mark():
    r = Rig()
    r.run(5)
    r.k.on_command(r.t, {"op": "place", "pose": [3.0, 1.0, 0.0]})
    act = r.run(2)
    r.k.on_fit(act[1], None, act[5])
    assert r.k.offer["hand"]
    for _ in range(3):
        drive(r, 0.25)
        r.odom = compose(r.odom, (0.0, 0.0, math.pi))         # turned round: ends near where it began
        r.run(0.1)
    act = r.run(8)
    assert (act[0], act[2]) == ("search", "place")


def test_find_pressed_by_hand_waits_only_the_short_while():
    r = Rig().offered()
    drive(r, 1.3)
    r.k.on_command(r.t, {"op": "find"})
    assert r.run(2)[2] == "find"
