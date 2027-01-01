# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Explore: which edge of the map to go to next, and the states of the mode."""
import math

import numpy as np

from r2_nav.explore_core import Explorer, GoalWatch, LowThings, Trail, edges, with_robot
from r2_nav.grid_map import GridMap

RES = 0.05
PLAN = 0.45


def grid(cells, x0, y0):
    return GridMap(cells.shape[1], cells.shape[0], RES, x0, y0, cells.astype(np.int8))


def box(w_m, h_m, fill=0):
    """A room of w x h with its walls, its bottom left corner at (0, 0)."""
    c = np.full((round(h_m / RES), round(w_m / RES)), fill)
    c[0, :] = c[-1, :] = c[:, 0] = c[:, -1] = 100
    return c


def corridor():
    """1.4 m wide, R2 at (0, 0): the lidar does not see behind, the map starts 6 cm ahead of him."""
    c = np.zeros((28, 100))
    c[0, :] = c[-1, :] = 100
    c[:, 50:] = -1                                   # known 2.5 m ahead
    return grid(c, 0.06, -0.7)


def test_robot_outside_his_own_map_still_gets_goals():
    g = corridor()
    assert g.to_cell(0.0, 0.0) is None
    pose = (0.0, 0.0, 0.0)
    got = edges(with_robot(g, pose), pose, PLAN)
    assert got and got[0].goal[0] > 0.7


def test_the_way_back_to_a_start_the_lidar_never_saw():
    trail = Trail()
    for i in range(21):
        trail.add((i * 0.1, 0.0, 0.0))
    assert len(trail.points) in (5, 6)                  # one every 0.4 m
    big = with_robot(corridor(), (2.0, 0.0, 0.0), trail.points)
    assert big.cells[big.to_cell(0.0, 0.0)] == 0 and big.cells[big.to_cell(0.0, 0.7)] != 0
    assert big.to_cell(-0.6, 0.0) is not None


def test_with_robot_never_frees_a_wall_and_keeps_the_map():
    g = corridor()
    big = with_robot(g, (0.0, 0.0, 0.0), foot_m=0.8)
    r, c = big.to_cell(0.3, 0.675)
    assert big.cells[r, c] == 100
    for x, y in ((1.0, 0.0), (2.0, 0.3), (4.0, 0.0)):
        assert big.cells[big.to_cell(x, y)] == g.cells[g.to_cell(x, y)]
    assert big.to_cell(-0.6, 0.0) is not None


def test_with_robot_leaves_a_map_that_holds_him_as_it_is():
    g = grid(box(6, 4), 0.0, 0.0)
    out = with_robot(g, (3.0, 2.0, 0.0))
    assert out.cells.shape == g.cells.shape and (out.cells == g.cells).all()


def test_closed_known_room_has_no_edges():
    assert edges(grid(box(6, 4), 0.0, 0.0), (3.0, 2.0, 0.0), PLAN) == []


def two_rooms(door):
    c = box(6, 4)
    c[:, 60] = 100                                   # a wall across at x = 3
    c[1:-1, 90:-1] = -1                              # the second room, half seen
    if door:
        c[28:52, 60] = 0
    return grid(c, 0.0, 0.0)


def test_an_edge_behind_a_wall_is_not_reached_through_it():
    pose = (1.5, 2.0, 0.0)
    assert edges(two_rooms(door=False), pose, PLAN) == []
    got = edges(two_rooms(door=True), pose, PLAN)
    assert got and all(e.goal[0] > 3.0 for e in got)


def test_the_goal_is_clear_of_walls_and_not_at_his_feet():
    g, pose = two_rooms(door=True), (4.2, 2.0, 0.0)
    for e in edges(g, pose, PLAN):
        assert math.hypot(e.goal[0] - pose[0], e.goal[1] - pose[1]) >= 0.5
        assert 0.4 < e.goal[1] < 3.6 and 3.4 < e.goal[0] < 5.6


def test_bad_centres_and_far_ones_are_left_out():
    g, pose = two_rooms(door=True), (1.5, 2.0, 0.0)
    got = edges(g, pose, PLAN)
    left = edges(g, pose, PLAN, bad=[got[0].centre])
    assert len(left) < len(got) and got[0].centre not in [e.centre for e in left]
    assert edges(g, pose, PLAN, start=pose[:2], radius=2.0) == []


def test_nowhere_free_near_him_is_no_edges():
    c = box(6, 4, fill=100)
    c[:, 80:] = -1
    assert edges(grid(c, 0.0, 0.0), (1.0, 2.0, 0.0), PLAN) == []


def test_low_things_block_and_clear():
    g, low = two_rooms(door=True), LowThings()
    assert low.overlay(0.0, g) is g
    low.add(0.0, [(1.0, 1.0), (50.0, 50.0), (float("nan"), 0.0)])     # one outside the map, one that is no point
    out = low.overlay(0.0, g)
    assert out.cells[out.to_cell(1.0, 1.0)] == 100 and g.cells[g.to_cell(1.0, 1.0)] == 0
    assert (out.cells != g.cells).sum() <= 9
    low.clear()
    assert low.overlay(0.0, g) is g


def test_a_wall_the_map_has_explains_what_a_sonar_heard():
    g, low = two_rooms(door=True), LowThings()
    low.add(0.0, [(2.8, 3.0), (0.2, 1.0)])                # 0.2 m from the wall across, and from the left one
    assert low.overlay(0.0, g) is g
    low.add(0.0, [(1.5, 1.0)])
    assert (low.overlay(0.0, g).cells != g.cells).sum() == 1


def test_someone_who_walked_past_the_door_does_not_shut_it_for_good():
    g, low = two_rooms(door=True), LowThings()
    low.add(0.0, [(1.5, 1.0)])
    low.add(20.0, [(1.5, 1.0)])                       # said again: from then
    assert low.overlay(45.0, g) is not g
    assert low.overlay(51.0, g) is g


def test_a_low_thing_in_the_door_closes_it():
    g, low = two_rooms(door=True), LowThings()
    low.add(0.0, [(3.0, 2.0)])
    assert edges(low.overlay(0.0, g), (1.5, 2.0, 0.0), PLAN) == []


# ---------- the states ----------
CFG = {"plan_radius": PLAN, "radius": 8.0, "max_minutes": 15, "go_back": True}


class Run:
    """R2 with a fake clock: each goal ends as asked, and the map it sees next is chosen by hand."""

    slam_on, withdrawn = True, 0

    def __init__(self, g, pose=(1.5, 2.0, 0.0), cfg=CFG):
        self.x = Explorer(cfg)
        self.t, self.grid, self.maps, self.pose, self.loc = 0.0, g, 1, pose, True
        self.nav, self.goals, self.saves, self.out = ("busy", ""), [], 0, None
        self.x.start(self.t)

    def step(self, dt=0.5, slam="mapping"):
        self.t += dt
        self.out = self.x.step(self.t, self.pose, self.loc, self.grid, self.maps, self.nav, slam, self.slam_on)
        if self.out.goal is not None:
            self.goals.append(self.out.goal)
            self.nav = ("busy", "")
        self.saves += self.out.save
        self.withdrawn += self.out.withdraw
        return self.out

    def go(self, seconds):
        for _ in range(int(seconds / 0.5)):
            self.step()

    def arrive(self, new_map=None):
        self.pose, self.nav = (*self.goals[-1], 0.0), ("arrived", "")
        self.step()
        if new_map is not None:
            self.grid = new_map
        self.maps += 1                               # the map made from there comes after
        self.step()


def all_seen():
    c = two_rooms(door=True).cells.copy()
    c[c == -1] = 0
    return grid(c, 0.0, 0.0)


def test_goes_to_an_edge_then_waits_for_a_newer_map():
    r = Run(two_rooms(door=True))
    r.step()
    assert r.out.state == "exploring" and len(r.goals) == 1
    r.go(5)
    assert len(r.goals) == 1                         # said once
    r.pose, r.nav = (*r.goals[0], 0.0), ("arrived", "")
    r.go(10)
    assert len(r.goals) == 1 and "map" in r.out.why  # the old map would give the same edge


def test_finished_goes_back_to_the_start_then_saves_once():
    r = Run(two_rooms(door=True))
    r.step()
    r.arrive(all_seen())
    r.go(2)
    r.maps += 1                                      # a second look at a newer map: still nothing
    r.go(2)
    assert r.out.state == "returning" and math.dist(r.goals[-1], (1.5, 2.0)) < 0.01
    r.arrive()
    r.go(5)
    assert r.out.state == "done" and r.saves == 1 and len(r.goals) == 2


def test_same_edge_after_arriving_is_dropped():
    r = Run(two_rooms(door=True))
    r.step()
    for _ in range(12):
        if r.x.state != "exploring":
            break
        r.arrive()                                   # the map never changes: every edge is dropped in the end
        r.go(2)
    assert r.x.state == "returning" and r.x.dropped >= 1


def test_no_progress_for_25_s_gives_the_edge_up():
    r = Run(two_rooms(door=True))
    r.step()
    r.go(24)
    assert r.x.dropped == 0
    r.go(3)
    assert r.x.dropped == 1


def test_moving_slowly_is_progress():
    r = Run(two_rooms(door=True))
    r.step()
    for _ in range(60):
        r.pose = (r.pose[0] + 0.02, 2.0, 0.0)
        r.step()
    assert r.x.dropped == 0


def test_given_up_edge_waits_only_a_little():
    r = Run(two_rooms(door=True))
    r.step()
    r.nav = ("gave up", "boxed in")
    r.go(7)
    assert r.x.dropped == 1 and (len(r.goals) == 2 or r.x.state != "exploring" or "map" in r.out.why)


def test_time_limit_goes_back():
    r = Run(two_rooms(door=True), cfg={**CFG, "max_minutes": 1})
    r.step()
    for i in range(130):
        r.pose = (2.3 + 0.2 * (i // 20 % 2), 2.0, 0.0)     # to and fro, never there
        r.step()
    assert r.out.state == "returning" and "time" in r.out.why


def finish(r):
    r.step()
    r.arrive(all_seen())
    r.go(2)
    r.maps += 1
    r.go(2)


def test_start_unreachable_still_saves_and_says_so():
    r = Run(two_rooms(door=True))
    finish(r)
    r.nav = ("gave up", "no route through")
    r.go(3)
    assert r.out.state == "returning" and "again" in r.out.why and r.saves == 0
    for _ in range(2):
        r.go(6)
        r.nav = ("gave up", "no route through")
        r.go(1)
    assert r.out.state == "done" and r.saves == 1 and "stayed" in r.out.why
    assert len([g for g in r.goals if g == r.goals[-1]]) == 3       # three tries, no more


def test_all_seen_he_goes_on_round_the_places_he_left_longest_ago():
    r = Run(two_rooms(door=True), cfg={**CFG, "go_back": False})
    finish(r)
    assert r.x.state == "strolling" and r.saves == 1 and len(r.goals) == 2
    for _ in range(12):
        r.t += 20                                    # the way there
        r.arrive()
        r.go(2)
    been = r.goals[1:]
    assert r.x.state == "strolling" and r.saves == 1 and len(been) >= 12
    assert any(x < 2.5 for x, _y in been) and any(x > 3.5 for x, _y in been)        # both rooms
    assert all(math.dist(a, b) > 0.8 for a, b in zip(been, been[1:]))
    r.t = 15 * 60 + 1
    r.go(3)
    assert r.out.state == "done" and "time" in r.out.why


def test_a_place_he_cannot_get_to_is_left_for_later():
    r = Run(two_rooms(door=True), cfg={**CFG, "go_back": False})
    finish(r)
    first = r.goals[-1]
    r.nav = ("gave up", "someone in the way")
    r.go(8)
    assert r.x.state == "strolling" and math.dist(r.goals[-1], first) > 0.8


def test_a_new_edge_goes_before_the_stroll():
    r = Run(two_rooms(door=True), cfg={**CFG, "go_back": False})
    finish(r)
    r.t += 200                                       # and one given up long ago counts again
    r.arrive(two_rooms(door=True))                  # the next place is already chosen
    r.arrive()
    r.go(3)
    assert r.x.state == "exploring"


def test_no_map_for_30_s_stops_and_gives_no_goal():
    r = Run(None)
    r.go(29)
    assert r.out.state == "waiting"
    r.go(3)
    assert r.out.state == "stopped" and "map" in r.out.why and not r.goals


def test_losing_the_pose_half_way_stops():
    r = Run(two_rooms(door=True))
    r.step()
    r.pose = None
    r.go(32)
    assert r.out.state == "stopped" and r.saves == 0 and len(r.goals) == 1


def test_without_slam_it_never_gives_a_goal():
    for slam in ("off", "localize"):
        r = Run(two_rooms(door=True))
        for _ in range(50):
            r.step(slam=slam)
        assert r.out.state == "stopped" and "slam:=mapping" in r.out.why and not r.goals


def test_goals_are_in_odom_until_it_is_localized():
    r = Run(two_rooms(door=True))
    r.loc = False
    r.step()
    assert r.out.frame == "odom"


def test_a_place_with_nothing_to_see_is_done_without_moving():
    r = Run(grid(box(6, 4), 0.0, 0.0), pose=(3.0, 2.0, 0.0))
    r.step()
    r.maps += 1
    r.go(3)
    assert r.out.state == "done" and not r.goals and r.saves == 1   # he is at the start already


def test_cancel_holds_until_started_again():
    r = Run(two_rooms(door=True))
    r.step()
    r.x.cancel("cancelled")
    r.go(60)
    assert r.out.state == "stopped" and r.out.why == "cancelled" and len(r.goals) == 1
    r.x.start(r.t)
    r.step()
    assert r.out.state == "exploring" and len(r.goals) == 2


def test_a_goal_dropped_is_withdrawn_once():
    r = Run(two_rooms(door=True), cfg={**CFG, "max_minutes": 1, "go_back": False})
    r.step()
    r.go(27)                                         # not getting any nearer
    assert r.x.dropped == 1 and r.withdrawn == 1
    r.go(40)
    assert r.out.state == "done" and r.x.goal is None
    assert r.withdrawn >= 2 and not r.out.withdraw   # and at the end


def test_arriving_withdraws_nothing():
    r = Run(two_rooms(door=True))
    r.step()
    r.arrive(all_seen())
    assert r.withdrawn == 0


def test_losing_the_pose_withdraws_the_goal():
    r = Run(two_rooms(door=True))
    r.step()
    r.pose = None
    r.go(32)
    assert r.out.state == "stopped" and r.withdrawn == 1


def test_lost_with_slam_working_he_goes_on_in_odom():
    r = Run(two_rooms(door=True))
    r.step()
    r.loc, r.nav = False, ("gave up", "lost on the map")
    r.go(8)
    assert len(r.goals) >= 2 and r.x.state == "exploring"


def test_no_goals_while_slam_says_nothing():
    r = Run(two_rooms(door=True))
    r.step()
    r.loc, r.slam_on, r.nav = False, False, ("gave up", "lost on the map")
    for _ in range(100):
        r.maps += 1
        r.step()
    assert len(r.goals) == 1 and "map does not answer" in r.out.why
    r.slam_on = True
    r.go(1)
    assert len(r.goals) == 2


def test_no_new_map_gives_no_goals():
    r = Run(two_rooms(door=True), cfg={**CFG, "go_back": False})
    r.step()
    r.pose, r.nav = (*r.goals[0], 0.0), ("arrived", "")
    r.go(120)
    n = len(r.goals)
    r.go(60)
    assert "no new map" in r.out.why and len(r.goals) == n
    r.maps += 1
    r.go(3)
    assert "no new map" not in r.out.why


def test_the_map_is_only_worked_out_to_look():
    r = Run(two_rooms(door=True))
    g, calls = r.grid, []
    r.grid = lambda: calls.append(1) or g
    r.go(10)
    assert len(r.goals) == 1 and len(calls) == 1


# ---------- how a goal is going ----------
def test_the_last_goals_word_is_not_this_ones():
    w = GoalWatch()
    w.sent(10.0, "map")
    assert w.look(10.5, "idle", "arrived")[0] == "busy"      # map_nav has not taken it yet
    assert w.look(11.0, "following", "")[0] == "busy"
    assert w.look(20.0, "idle", "arrived") == ("arrived", "")
    w.sent(30.0, "map")
    assert w.look(33.5, "idle", "arrived")[0] == "gave up"   # never taken
    w.sent(40.0, "map")
    w.look(41.0, "following", "")
    assert w.look(50.0, "idle", "gave up: lost on the map") == ("gave up", "gave up: lost on the map")


def test_no_way_there_is_given_up_after_a_second_try():
    w = GoalWatch()
    w.sent(0.0, "map")
    assert w.look(1.0, "no path", "no route through")[0] == "busy"
    assert w.look(3.0, "following", "")[0] == "busy"         # found one
    assert w.look(4.0, "no path", "no route through")[0] == "busy"
    assert w.look(10.5, "no path", "no route through") == ("gave up", "no route through")


def test_goals_in_odom_follow_the_navigator_that_says_it_once():
    w = GoalWatch()
    w.sent(0.0, "odom")
    w.on_nav(0.5, "arrived")                          # the goal before's
    assert w.look(0.6, "idle", "arrived")[0] == "busy"
    w.on_nav(5.0, "going")
    w.on_nav(5.1, "arrived")
    w.on_nav(5.2, "idle")
    assert w.look(5.5, "off", "")[0] == "arrived"
    w.sent(6.0, "odom")
    assert w.look(6.5, "off", "")[0] == "busy"
    w.on_nav(9.0, "gave up")
    assert w.look(9.5, None, "")[0] == "gave up"
