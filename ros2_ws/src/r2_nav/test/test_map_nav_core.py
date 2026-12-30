# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""map_nav's pure core: plan on the map, carrot goals, route patrol, localization state."""
import numpy as np
import pytest

from r2_nav.astar import carrot
from r2_nav.grid_map import GridMap
from r2_nav.map_nav_core import MapNav, follow_carrot


def _grid(occ):       # occ: bool array, row = y, col = x; 0.05 m cells, origin (-3, -2): a 6 x 4 m room
    return GridMap.from_fields(occ.shape[1], occ.shape[0], 0.05, -3.0, -2.0, np.where(occ, 100, 0).ravel().tolist())


def _walls():
    occ = np.zeros((80, 120), dtype=bool)
    occ[0, :] = occ[-1, :] = occ[:, 0] = occ[:, -1] = True
    return occ


def room_grid():      # a wall across at x = 0 (col 60) with a 1.2 m door at y in [-0.6, 0.6] (rows 28-51)
    occ = _walls()
    occ[:, 60] = True
    occ[28:52, 60] = False
    return _grid(occ)


def closed_wall_grid():
    occ = _walls()
    occ[:, 60] = True
    return _grid(occ)


CFG = {"plan_radius": 0.45, "lookahead": 0.8, "replan_s": 5.0, "off_path_m": 0.5, "downsample": 2, "fallback_s": 15.0}


def _goto(grid=None, goal=(2.0, 1.0)):
    mn = MapNav(CFG)
    mn.on_map(grid or room_grid())
    mn.on_mode("goto", True)
    mn.on_goal(0.0, *goal)
    return mn


# ---------- the brief's tests ----------
def test_goto_on_the_map_gives_a_carrot_then_the_final_goal():
    mn = _goto()
    out = mn.step(0.0, (-2.0, -1.0, 0.0), "ok")
    assert out.state == "following" and not out.final and out.target
    out = mn.step(1.0, (1.8, 0.9, 0.0), "ok")
    assert out.final and out.target == pytest.approx((2.0, 1.0), abs=0.1)


def test_a_wide_way_is_taken_first_the_narrow_one_when_there_is_no_other():
    occ = _walls()
    occ[:, 60] = True
    occ[2:24, 60] = False                             # a 1.1 m gap near the start, a 1.7 m one further off
    occ[42:76, 60] = False
    both = _grid(occ)
    occ[42:76, 60] = True
    narrow = _grid(occ)

    def crossing(grid, wide):
        mn = MapNav(CFG)
        mn.wide = wide
        mn.on_map(grid)
        mn.on_mode("goto", True)
        mn.on_goal(0.0, 2.0, -1.3)
        path = mn.step(0.0, (-2.0, -1.3, 0.0), "ok").path
        return max(y for _x, y in path)
    assert crossing(both, 0.0) < 0 < crossing(both, 0.65)
    assert crossing(narrow, 0.65) < 0


def test_explore_over_with_the_way_shut_stays_over_when_it_opens():
    from r2_nav.explore_core import Explorer
    mn = _goto(closed_wall_grid(), (2.0, 0.0))
    x = Explorer({"plan_radius": CFG["plan_radius"], "radius": 8.0, "max_minutes": 1, "go_back": False})
    pose = (-2.0, 0.0, 0.0)
    x.start(0.0)
    x.start_at, x.state = pose[:2], "exploring"
    x._give(0.0, pose, (2.0, 0.0), "map")
    t = 0.0
    while t < 70:
        t += 0.5
        assert mn.step(t, pose, "ok").state in ("no path", "idle")
        if x.step(t, pose, True, closed_wall_grid(), int(t), ("busy", "")).withdraw:
            mn.on_cancel()
    assert x.state == "done"
    mn.on_map(room_grid())
    for i in range(40):
        out = mn.step(t + i, pose, "ok")
        assert out.state == "idle" and out.target is None


def test_replans_when_off_the_path():
    mn = _goto()
    first = mn.step(0.0, (-2.0, -1.0, 0.0), "ok").path
    again = mn.step(0.2, (-2.0, 0.5, 0.0), "ok").path
    assert again[0] != first[0]


def test_a_goal_behind_a_wall_with_no_door_is_no_path():
    mn = _goto(closed_wall_grid(), (2.0, 0.0))
    out = mn.step(0.0, (-2.0, 0.0, 0.0), "ok")
    assert out.state == "no path" and out.target is None


def test_route_patrol_goes_point_to_point_and_skips_the_unreachable():
    mn = MapNav(CFG)
    mn.on_map(room_grid())
    mn.on_mode("patrol", True)
    mn.on_route([(-2.0, 1.0), (50.0, 50.0), (2.0, -1.0)])
    assert mn.step(0.0, (-2.0, -1.0, 0.0), "ok").route_i == 0
    mn.on_nav_state("arrived")
    out = mn.step(0.1, (-2.0, 1.0, 0.0), "ok")
    assert out.route_i == 2                                   # (50, 50) is off the map: skipped


def test_lost_holds_then_patrol_falls_back_after_fallback_s():
    mn = MapNav(CFG)
    mn.on_map(room_grid())
    mn.on_mode("patrol", True)
    mn.on_route([(-2.0, 1.0)])
    assert mn.step(0.0, (-2.0, -1.0, 0.0), "lost").state == "lost"
    assert mn.step(15.1, (-2.0, -1.0, 0.0), "lost").state == "fallback"


def test_goto_lost_too_long_gives_up():
    mn = _goto()
    mn.step(0.0, (0, 0, 0), "lost")
    out = mn.step(15.1, (0, 0, 0), "lost")
    assert out.target is None and "lost on the map" in out.why


def test_other_modes_are_off():
    mn = MapNav(CFG)
    mn.on_map(room_grid())
    mn.on_mode("free", True)
    assert mn.step(0.0, (0, 0, 0), "ok").state == "off"


# ---------- the controller's rulings ----------
def test_waiting_for_the_map_never_gives_a_goal():
    mn = MapNav(CFG)
    mn.on_mode("goto", True)
    mn.on_goal(0.0, 2.0, 1.0)
    out = mn.step(0.0, (-2.0, -1.0, 0.0), "ok")
    assert out.state == "idle" and out.why == "waiting for the map" and out.target is None


@pytest.mark.parametrize("goal, start, grid, why", [
    ((50.0, 50.0), (-2.0, -1.0), room_grid, "goal outside the map"),
    ((2.0, 0.0), (-2.0, 0.0), closed_wall_grid, "no route through"),
    ((0.0, 1.5), (-2.0, -1.0), room_grid, "goal blocked (against a wall)"),
    ((2.0, 1.0), (-2.0, -1.0), "unknown", "goal in unknown space"),
])
def test_no_path_says_why(goal, start, grid, why):
    if grid == "unknown":
        occ = _walls()
        cells = np.where(occ, 100, 0)
        cells[10:70, 70:110] = -1                         # a patch never seen round the goal
        g = GridMap.from_fields(120, 80, 0.05, -3.0, -2.0, cells.ravel().tolist())
    else:
        g = grid()
    mn = _goto(g, goal)
    out = mn.step(0.0, (*start, 0.0), "ok")
    assert out.state == "no path" and out.target is None and why in out.why


def test_a_goal_moved_to_free_space_says_so():
    mn = _goto(goal=(2.0, 1.75))                       # 0.25 m from the top wall: inside the 0.45 m radius
    out = mn.step(0.0, (-2.0, -1.0, 0.0), "ok")
    assert out.state == "following" and "goal moved" in out.why and "cm to free space" in out.why


def test_a_goal_in_free_space_is_not_moved():
    out = _goto().step(0.0, (-2.0, -1.0, 0.0), "ok")
    assert "goal moved" not in out.why


def test_cancel_drops_the_goal():
    mn = _goto()
    assert mn.step(0.0, (-2.0, -1.0, 0.0), "ok").target is not None
    mn.on_cancel()
    out = mn.step(0.2, (-2.0, -1.0, 0.0), "ok")
    assert out.target is None and out.state == "idle" and "cancelled" in out.why


def test_goto_gave_up_on_a_carrot_drops_the_goal():
    mn = _goto()
    mn.step(0.0, (-2.0, -1.0, 0.0), "ok")
    mn.on_nav_state("going")
    mn.on_nav_state("gave up")
    out = mn.step(0.2, (-1.8, -1.0, 0.0), "ok")
    assert out.target is None and out.why == "gave up"
    mn.on_goal(1.0, 2.0, 1.0)                           # a new goal plans again
    assert mn.step(1.2, (-1.8, -1.0, 0.0), "ok").target is not None


def test_a_gave_up_that_lasts_is_one_event():
    mn = MapNav(CFG)
    mn.on_map(room_grid())
    mn.on_mode("patrol", True)
    mn.on_route([(-2.0, 1.0), (2.0, -1.0), (-2.0, -1.5)])
    mn.step(0.0, (-2.0, -1.0, 0.0), "ok")
    mn.on_nav_state("gave up")
    assert mn.step(0.2, (-2.0, -1.0, 0.0), "ok").route_i == 1
    mn.on_nav_state("gave up")                          # the same give-up, still reported
    assert mn.step(0.4, (-2.0, -1.0, 0.0), "ok").route_i == 1


def test_patrol_gave_up_on_a_carrot_skips_the_point():
    mn = MapNav(CFG)
    mn.on_map(room_grid())
    mn.on_mode("patrol", True)
    mn.on_route([(2.0, 1.0), (-2.0, 1.0)])
    out = mn.step(0.0, (-2.0, -1.0, 0.0), "ok")
    assert out.route_i == 0 and not out.final
    mn.on_nav_state("gave up")
    assert mn.step(0.2, (-2.0, -1.0, 0.0), "ok").route_i == 1


def test_a_give_up_of_another_goal_is_not_ours():
    mn = _goto()
    mn.step(0.0, (-2.0, -1.0, 0.0), "ok")
    mn.on_nav_state("gave up", goal_source="odom")
    assert mn.step(0.2, (-2.0, -1.0, 0.0), "ok").target is not None


def test_an_old_arrived_far_from_the_point_does_not_skip_it():
    mn = MapNav(CFG)
    mn.on_map(room_grid())
    mn.on_mode("patrol", True)
    mn.on_route([(-2.0, 1.0), (2.0, 1.0)])
    mn.step(0.0, (-2.0, 0.6, 0.0), "ok")                # close: the target is the point itself
    mn.on_nav_state("arrived")
    assert mn.step(0.2, (-2.0, 1.0, 0.0), "ok").route_i == 1
    mn.on_nav_state("idle")
    mn.on_nav_state("arrived")                          # the previous point's, late: R2 is far from (2, 1)
    assert mn.step(0.4, (-2.0, 1.0, 0.0), "ok").route_i == 1


def test_goto_arrived_ends_the_goal():
    mn = _goto(goal=(-1.5, -1.0))
    assert mn.step(0.0, (-2.0, -1.0, 0.0), "ok").final
    mn.on_nav_state("arrived")
    out = mn.step(0.2, (-1.5, -1.0, 0.0), "ok")
    assert out.target is None and out.state == "idle" and out.why == "arrived"


def test_patrol_lost_gives_no_target_at_once():
    mn = MapNav(CFG)
    mn.on_map(room_grid())
    mn.on_mode("patrol", True)
    mn.on_route([(-2.0, 1.0)])
    assert mn.step(0.0, (-2.0, -1.0, 0.0), "ok").target is not None
    assert mn.step(0.2, (-2.0, -1.0, 0.0), "lost").target is None


def test_goto_lost_holds_the_goal_until_fallback_s():
    mn = _goto()
    out = mn.step(0.0, (-2.0, -1.0, 0.0), "lost")
    assert out.state == "lost" and out.target is None
    out = mn.step(10.0, (-2.0, -1.0, 0.0), "ok")       # found again before fallback_s: carries on
    assert out.state == "following" and out.target is not None


def test_a_route_none_can_reach_is_route_done():
    mn = MapNav(CFG)
    mn.on_map(room_grid())
    mn.on_mode("patrol", True)
    mn.on_route([(50.0, 50.0), (60.0, 60.0)])
    out = mn.step(0.0, (-2.0, -1.0, 0.0), "ok")
    assert out.state == "route done" and out.target is None


def test_autonomous_off_is_off():
    mn = _goto()
    mn.on_mode("goto", False)
    assert mn.step(0.0, (-2.0, -1.0, 0.0), "ok").state == "off"


def test_replans_every_replan_s():
    mn = _goto()
    mn.step(0.0, (-2.0, -1.0, 0.0), "ok")
    plans = mn.plans
    mn.step(1.0, (-1.9, -0.95, 0.0), "ok")
    assert mn.plans == plans
    mn.step(5.1, (-1.9, -0.95, 0.0), "ok")
    assert mn.plans == plans + 1


# ---------- the carrot does not jump to a later leg of a path that doubles back ----------
U_PATH = [(0.0, 0.0), (2.0, 0.0), (2.0, 0.4), (0.0, 0.4)]


def test_plain_carrot_would_jump_to_the_way_back():
    _, remaining, _ = carrot(U_PATH, (0.5, 0.25), 0.8)
    assert remaining < 1.0                                # projected on the last leg: the trap


def test_follow_carrot_keeps_to_the_leg_it_is_on():
    target, remaining, final, s, off = follow_carrot(U_PATH, 0.0, (0.5, 0.25), 0.8, window=1.3)
    assert target == pytest.approx((1.3, 0.0)) and remaining == pytest.approx(4.4 - 0.5)
    assert not final and s == pytest.approx(0.5) and off == pytest.approx(0.25)


def test_follow_carrot_moves_on_with_the_progress():
    _, _, _, s, _ = follow_carrot(U_PATH, 2.2, (1.5, 0.45), 0.8, window=1.3)
    assert s == pytest.approx(2.9)                        # on the way back now
    target, remaining, final, _, _ = follow_carrot(U_PATH, 4.1, (0.3, 0.4), 0.8, window=1.3)
    assert final and target == (0.0, 0.4) and remaining == pytest.approx(0.3)


def test_follow_carrot_never_goes_back_past_its_progress():
    _, _, _, s, _ = follow_carrot(U_PATH, 3.0, (1.7, 0.05), 0.8, window=1.3)
    assert s == pytest.approx(3.0)                        # on the way back: not back to 1.7 m, nor to the outward leg


# ---------- the node's frame arithmetic and settings (map_nav_node, no ROS running) ----------
def test_map_to_odom_and_back():
    from r2_nav.map_nav_node import compose, to_child
    map_odom = (1.0, -0.5, 0.7)
    odom_pose = (0.4, 0.3, 0.2)
    x, y, th = compose(map_odom, odom_pose)
    assert to_child(map_odom, x, y) == pytest.approx(odom_pose[:2])
    assert th == pytest.approx(0.9)
    assert compose((0.0, 0.0, 1.5707963267948966), (1.0, 0.0, 0.0))[:2] == pytest.approx((0.0, 1.0))


def test_null_settings_come_from_the_hardware():
    from r2_nav.map_nav_node import map_cfg
    from r2_nav.nav_core import parse_nav
    block = parse_nav("")["map"]
    pi5 = map_cfg(block, {"planner_replan_s": 2.0, "planner_downsample": 1})
    assert pi5["replan_s"] == 2.0 and pi5["downsample"] == 1
    assert map_cfg(block, {})["replan_s"] == 5.0                       # unknown hardware: the Pi 4's
    fixed = map_cfg(parse_nav("map: {downsample: 3}")["map"], {"planner_downsample": 1})
    assert fixed["downsample"] == 3                                      # nav.yaml wins when it says


# ---------- review fixes ----------
def _patrol(route, grid=None, cfg=CFG):
    mn = MapNav(cfg)
    mn.on_map(grid or room_grid())
    mn.on_mode("patrol", True)
    mn.on_route(route)
    return mn


def thick_wall_grid():  # the left metre is solid: nowhere free within the 0.5 m start snap of x = -2.9
    occ = _walls()
    occ[:, :20] = True
    return _grid(occ)


@pytest.mark.parametrize("grid, stuck", [(thick_wall_grid, (-2.9, 0.0, 0.0)),     # against a wall
                                         (room_grid, (-3.5, 0.0, 0.0))])          # off the map
def test_patrol_with_r2_against_a_wall_skips_no_point_and_goes_on_once_free(grid, stuck):
    mn = _patrol([(-1.0, 1.0), (2.0, -1.0)], grid())
    out = mn.step(0.0, stuck, "ok")
    assert out.state == "no path" and out.target is None and out.route_i == 0
    assert "too close to a wall" in out.why
    out = mn.step(5.0, stuck, "ok")
    assert out.route_i == 0 and out.state == "no path"      # still not the point's fault
    out = mn.step(5.2, (-1.0, -1.0, 0.0), "ok")             # the wander moved it away
    assert out.state == "following" and out.route_i == 0 and out.target is not None


def test_goto_with_r2_against_a_wall_holds_then_gives_up_after_fallback_s():
    mn = _goto(thick_wall_grid())
    out = mn.step(0.0, (-2.9, 0.0, 0.0), "ok")
    assert out.state == "no path" and out.target is None and mn.goal is not None
    out = mn.step(15.1, (-2.9, 0.0, 0.0), "ok")
    assert out.target is None and mn.goal is None and "too close to a wall" in out.why


def test_goto_with_r2_against_a_wall_carries_on_once_free():
    mn = _goto(thick_wall_grid())
    mn.step(0.0, (-2.9, 0.0, 0.0), "ok")
    assert mn.step(10.0, (-1.0, -1.0, 0.0), "ok").state == "following"
    out = mn.step(20.0, (-2.9, 0.0, 0.0), "ok")            # stuck again: the timer starts again
    assert out.state == "no path" and mn.goal is not None


def test_route_done_is_tried_again_after_a_mode_change():
    mn = _patrol([(50.0, 50.0), (-2.0, 1.0)])
    mn.patrol.fails = 2                                      # as if both had failed
    assert mn.step(0.0, (-2.0, -1.0, 0.0), "ok").state == "route done"
    mn.on_mode("patrol", False)
    mn.on_mode("patrol", True)
    out = mn.step(0.2, (-2.0, -1.0, 0.0), "ok")
    assert out.state == "following" and out.route_i == 1


def test_arrived_counts_within_a_wide_goal_tolerance():
    mn = _patrol([(-2.0, 1.0), (2.0, -1.0)], cfg=dict(CFG, goal_tolerance=1.0))
    mn.step(0.0, (-2.0, -1.0, 0.0), "ok")
    mn.on_nav_state("arrived")                               # 1.1 m from the point: inside 1.0 + 0.2
    assert mn.step(0.2, (-2.0, -0.1, 0.0), "ok").route_i == 1


def test_arrived_far_from_the_point_does_not_count_with_the_default_tolerance():
    mn = _patrol([(-2.0, 1.0), (2.0, -1.0)])
    mn.step(0.0, (-2.0, -1.0, 0.0), "ok")
    mn.on_nav_state("arrived")
    assert mn.step(0.2, (-2.0, -0.1, 0.0), "ok").route_i == 0


def test_unknown_is_lost_said_as_not_localized_yet():
    out = _goto().step(0.0, (-2.0, -1.0, 0.0), "unknown")
    assert out.state == "lost" and out.why.startswith("not localized yet") and out.target is None


def test_a_cleared_map_plans_nothing():
    mn = _goto()
    assert mn.step(0.0, (-2.0, -1.0, 0.0), "ok").target is not None
    mn.clear_map()
    out = mn.step(0.2, (-2.0, -1.0, 0.0), "ok")
    assert out.target is None and out.path == []


def test_map_cfg_carries_the_goal_tolerance():
    from r2_nav.map_nav_node import map_cfg
    from r2_nav.nav_core import parse_nav
    nav = parse_nav("goal_tolerance: 1.0")
    assert MapNav(map_cfg(nav["map"], {}, nav["goal_tolerance"])).arrived_near == pytest.approx(1.2)
    assert MapNav(map_cfg(nav["map"], {})).arrived_near == pytest.approx(0.6)


# ---------- S11 final review fixes ----------
def test_an_odom_goal_drops_the_map_goal():           # I1: the user's latest goal wins
    mn = _goto()
    assert mn.step(0.0, (-2.0, -1.0, 0.0), "ok").target is not None
    mn.on_odom_goal()
    out = mn.step(0.2, (-2.0, -1.0, 0.0), "ok")
    assert out.target is None and out.state == "idle" and out.why == "replaced by an odom goal"


def test_a_map_goal_held_while_lost_does_not_come_back_after_an_odom_goal():
    mn = _goto()
    assert mn.step(0.0, (-2.0, -1.0, 0.0), "lost").target is None    # lost: the goal is held
    mn.on_odom_goal()                                                # the console sent an odom goal meanwhile
    out = mn.step(1.0, (-2.0, -1.0, 0.0), "ok")                      # localized again within fallback_s
    assert out.target is None and out.state == "idle"


def test_an_odom_goal_leaves_the_patrol_route():
    mn = MapNav(CFG)
    mn.on_map(room_grid())
    mn.on_mode("patrol", True)
    mn.on_route([(-2.0, 1.0), (2.0, -1.0)])
    mn.on_odom_goal()
    assert mn.step(0.0, (-2.0, -1.0, 0.0), "ok").target is not None


def test_while_mapping_a_low_match_is_not_localized_yet():     # M7: the map is still growing
    mn = MapNav(CFG, mapping=True)
    mn.on_map(room_grid())
    mn.on_mode("goto", True)
    mn.on_goal(0.0, 2.0, 1.0)
    out = mn.step(0.0, (-2.0, -1.0, 0.0), "lost", loc_why="scan does not match the map")
    assert out.state == "lost" and out.target is None
    assert out.why.startswith("not localized yet: the map is still growing")
    out = _goto().step(0.0, (-2.0, -1.0, 0.0), "lost", loc_why="scan does not match the map")
    assert out.why.startswith("scan does not match the map")      # localizing: lost is lost


def test_the_match_follows_the_profile_slam_range():
    from r2_nav.map_nav_node import match_range
    from r2_sensors.hardware import capabilities
    assert match_range(capabilities("pi4")) == 6.0
    assert match_range(capabilities("sim")) == 6.0
    assert match_range(capabilities("pi5_8gb")) == 8.0
    assert match_range({}) == 6.0                                      # unknown hardware: the Pi 4's



# ---------- B14: the Nav2 backend ----------
def test_nav2_backend_sends_one_navigate_to_pose_and_cancels_when_lost():
    mn = MapNav(CFG, backend="nav2"); mn.on_map(room_grid()); mn.on_mode("goto", True); mn.on_goal(0.0, 2.0, 1.0)
    assert mn.step(0.0, (-2.0, -1.0, 0.0), "ok").request == {"action": "navigate_to_pose", "pose": (2.0, 1.0)}
    assert mn.step(0.2, (-1.9, -1.0, 0.0), "ok").request is None          # no resend
    assert mn.step(0.4, (-1.9, -1.0, 0.0), "lost").request == {"action": "cancel"}


def test_nav2_backend_never_gives_a_path_goal():
    mn = MapNav(CFG, backend="nav2"); mn.on_map(room_grid()); mn.on_mode("goto", True); mn.on_goal(0.0, 2.0, 1.0)
    assert all(mn.step(t / 5, (-2.0, -1.0, 0.0), "ok").target is None for t in range(40))   # past replan_s too


def test_nav2_backend_route_uses_the_same_patrol_semantics():
    mn = MapNav(CFG, backend="nav2"); mn.on_map(room_grid()); mn.on_mode("patrol", True)
    mn.on_route([(-2.0, 1.0), (2.0, -1.0)])
    assert mn.step(0.0, (-2.0, -1.0, 0.0), "ok").request["action"] == "follow_waypoints"
    mn.on_action_result("ABORTED"); assert mn.step(0.1, (-2.0, -1.0, 0.0), "ok").route_i == 1


def test_nav2_success_with_every_point_missed_is_giving_up():   # SUCCEEDED with misses: not verified, so read both
    mn = MapNav(CFG, backend="nav2"); mn.on_map(room_grid()); mn.on_mode("patrol", True)
    mn.on_route([(-2.0, 1.0), (2.0, -1.0)]); mn.step(0.0, (-2.0, -1.0, 0.0), "ok")
    mn.on_action_result("SUCCEEDED", missed=(1,)); out = mn.step(0.1, (-2.0, -1.0, 0.0), "ok")
    assert "skipped points 2" in out.why                         # some missed: the route goes on, the console says which
    mn2 = MapNav(CFG, backend="nav2"); mn2.on_map(room_grid()); mn2.on_mode("goto", True); mn2.on_goal(0.0, 2.0, 1.0)
    mn2.step(0.0, (-2.0, -1.0, 0.0), "ok"); mn2.on_action_result("SUCCEEDED", missed=(0,))
    assert "gave up" in mn2.step(0.1, (-2.0, -1.0, 0.0), "ok").why


@pytest.mark.parametrize("backend", ["light", "nav2"])
def test_both_tiers_publish_the_same_state_keys(backend):
    mn = MapNav(CFG, backend=backend); mn.on_map(room_grid()); mn.on_mode("goto", True)
    assert set(vars(mn.step(0.0, (0, 0, 0), "ok"))) >= {"state", "why", "route_i", "path"}


def _nav2_goto():
    mn = MapNav(CFG, backend="nav2")
    mn.on_map(room_grid())
    mn.on_mode("goto", True)
    mn.on_goal(0.0, 2.0, 1.0)
    assert mn.step(0.0, (-2.0, -1.0, 0.0), "ok").request["action"] == "navigate_to_pose"
    return mn


def _nav2_patrol(route=((-2.0, 1.0), (2.0, -1.0), (2.0, 1.0))):
    mn = MapNav(CFG, backend="nav2")
    mn.on_map(room_grid())
    mn.on_mode("patrol", True)
    mn.on_route(list(route))
    return mn


def test_nav2_goto_succeeded_is_arrived_and_aborted_is_gave_up():
    mn = _nav2_goto()
    mn.on_action_result("SUCCEEDED")
    out = mn.step(0.2, (2.0, 1.0, 0.0), "ok")
    assert (out.state, out.why, out.request) == ("idle", "arrived", None)
    mn = _nav2_goto()
    mn.on_action_result("ABORTED")
    out = mn.step(0.2, (-2.0, -1.0, 0.0), "ok")
    assert (out.state, out.request) == ("idle", None) and out.why.startswith("gave up")


def test_nav2_following_state_while_the_goal_is_out():
    mn = _nav2_goto()
    out = mn.step(0.2, (-1.9, -1.0, 0.0), "ok")
    assert out.state == "following" and out.target is None and out.path == []


@pytest.mark.parametrize("change", ["off", "follow", "patrol", "cancel", "odom_goal", "no_map"])
def test_nav2_goto_cancels_the_goal_on_every_way_out(change):
    mn = _nav2_goto()
    if change == "off":
        mn.on_mode("goto", False)
    elif change in ("follow", "patrol"):
        mn.on_mode(change, True)
    elif change == "cancel":
        mn.on_cancel()
    elif change == "odom_goal":
        mn.on_odom_goal()               # the odom goal drives (the navigator), Nav2 lets go
    else:
        mn.clear_map()
    assert mn.step(0.2, (-2.0, -1.0, 0.0), "ok").request == {"action": "cancel"}
    assert mn.step(0.4, (-2.0, -1.0, 0.0), "ok").request is None       # once


def test_nav2_relocalized_within_fallback_sends_the_goal_again_and_after_it_gives_up():
    mn = _nav2_goto()
    assert mn.step(0.2, (-2.0, -1.0, 0.0), "lost").request == {"action": "cancel"}
    assert mn.step(1.0, (-2.0, -1.0, 0.0), "ok").request["action"] == "navigate_to_pose"
    mn.step(2.0, (-2.0, -1.0, 0.0), "lost")
    out = mn.step(2.0 + CFG["fallback_s"], (-2.0, -1.0, 0.0), "lost")
    assert out.state == "idle" and "gave up" in out.why
    assert mn.step(30.0, (-2.0, -1.0, 0.0), "ok").request is None


def test_nav2_patrol_lost_cancels_and_falls_back_like_the_light_tier():
    mn = _nav2_patrol()
    assert mn.step(0.0, (-2.0, -1.0, 0.0), "ok").request["action"] == "follow_waypoints"
    out = mn.step(0.2, (-2.0, -1.0, 0.0), "lost")
    assert out.request == {"action": "cancel"} and out.state == "lost"
    assert mn.step(0.2 + CFG["fallback_s"], (-2.0, -1.0, 0.0), "lost").state == "fallback"


def test_nav2_route_request_starts_at_route_i_and_feedback_moves_route_i():
    mn = _nav2_patrol()
    req = mn.step(0.0, (-2.0, -1.0, 0.0), "ok").request
    assert req == {"action": "follow_waypoints", "poses": [(-2.0, 1.0), (2.0, -1.0), (2.0, 1.0)], "start": 0}
    mn.on_action_feedback(1)
    out = mn.step(0.2, (-2.0, -1.0, 0.0), "ok")
    assert out.route_i == 1 and out.request is None
    mn.on_action_result("ABORTED")                        # stuck on point 2: skipped, on from point 3
    req = mn.step(0.4, (-2.0, -1.0, 0.0), "ok").request
    assert req["action"] == "follow_waypoints" and req["start"] == 2
    assert "skipped points 2" in mn.step(0.6, (-2.0, -1.0, 0.0), "ok").why


def test_nav2_route_succeeded_goes_round_again_from_the_first_point():
    mn = _nav2_patrol()
    mn.step(0.0, (-2.0, -1.0, 0.0), "ok")
    mn.on_action_feedback(2)
    mn.on_action_result("SUCCEEDED")
    out = mn.step(0.2, (2.0, 1.0, 0.0), "ok")
    assert out.route_i == 0 and out.request["start"] == 0 and "skipped" not in out.why


def test_nav2_route_with_every_point_missed_is_route_done():
    mn = _nav2_patrol()
    mn.step(0.0, (-2.0, -1.0, 0.0), "ok")
    mn.on_action_result("SUCCEEDED", missed=(0, 1, 2))
    out = mn.step(0.2, (-2.0, -1.0, 0.0), "ok")
    assert out.state == "route done" and out.request is None


def test_nav2_patrol_cancel_holds_until_a_new_route_or_mode():
    mn = _nav2_patrol()
    mn.step(0.0, (-2.0, -1.0, 0.0), "ok")
    mn.on_cancel()                                        # /nav/cancel: the navigator holds too
    out = mn.step(0.2, (-2.0, -1.0, 0.0), "ok")
    assert out.request == {"action": "cancel"} and out.state == "idle" and out.why.startswith("cancelled")
    assert mn.step(0.4, (-2.0, -1.0, 0.0), "ok").request is None
    mn.on_route([(-2.0, 1.0), (2.0, -1.0)])
    assert mn.step(0.6, (-2.0, -1.0, 0.0), "ok").request["action"] == "follow_waypoints"


def test_nav2_a_new_goal_replaces_the_one_out():
    mn = _nav2_goto()
    mn.on_goal(0.3, -2.0, 1.0)
    assert mn.step(0.4, (-2.0, -1.0, 0.0), "ok").request == {"action": "navigate_to_pose", "pose": (-2.0, 1.0)}


def test_nav2_a_result_with_nothing_out_is_ignored():
    mn = _nav2_goto()
    mn.on_cancel()
    mn.step(0.2, (-2.0, -1.0, 0.0), "ok")
    mn.on_action_result("CANCELED")
    out = mn.step(0.4, (-2.0, -1.0, 0.0), "ok")
    assert out.why == "cancelled" and out.request is None


def test_light_backend_never_asks_nav2():
    mn = _goto()
    assert all(mn.step(t / 5, (-2.0, -1.0, 0.0), "ok").request is None for t in range(10))


def test_missed_indices_reads_both_result_shapes():
    from types import SimpleNamespace as NS
    from r2_nav.map_nav_node import missed_indices
    assert missed_indices(NS(missed_waypoints=[NS(index=1, error_code=0), NS(index=3, error_code=0)])) == (1, 3)
    assert missed_indices(NS(missed_waypoints=[2, 4])) == (2, 4)
    assert missed_indices(NS(error_code=0)) == ()
    assert missed_indices(None) == ()


def test_nav2_a_navigator_give_up_cancels_nav2_and_holds_the_route():
    mn = _nav2_patrol()
    mn.step(0.0, (-2.0, -1.0, 0.0), "ok")
    mn.on_nav_state("gave up", goal_source="nav2")                # the navigator's latch: Nav2 cannot drive
    out = mn.step(0.2, (-2.0, -1.0, 0.0), "ok")
    assert out.request == {"action": "cancel"} and out.state == "idle" and out.why.startswith("gave up")
    mn.on_route([(-2.0, 1.0), (2.0, -1.0)])                       # a new route lifts it
    assert mn.step(0.4, (-2.0, -1.0, 0.0), "ok").request["action"] == "follow_waypoints"
    mn = _nav2_goto()
    mn.on_nav_state("gave up", goal_source="nav2")
    out = mn.step(0.2, (-2.0, -1.0, 0.0), "ok")
    assert out.request == {"action": "cancel"} and out.why.startswith("gave up")


def test_nav2_not_available_drops_the_goal_and_holds_the_route():
    mn = _nav2_goto()
    mn.on_nav2_unavailable()
    out = mn.step(0.2, (-2.0, -1.0, 0.0), "ok")
    assert out.state == "idle" and out.why == "gave up: Nav2 not available" and out.request is None
    mn = _nav2_patrol(); mn.step(0.0, (-2.0, -1.0, 0.0), "ok")
    mn.on_nav2_unavailable()
    out = mn.step(0.2, (-2.0, -1.0, 0.0), "ok")
    assert out.state == "idle" and out.why.startswith("Nav2 not available") and out.request is None
    mn.on_route([(-2.0, 1.0), (2.0, -1.0)])
    assert mn.step(0.4, (-2.0, -1.0, 0.0), "ok").request["action"] == "follow_waypoints"


# ---------- map_nav_node's goal sending (fake action client, no ROS graph) ----------
class _Fut:
    def __init__(self, result=None, exc=None):
        self._r, self._e, self.cbs = result, exc, []

    def result(self):
        if self._e:
            raise self._e
        return self._r

    def done(self):
        return True

    def add_done_callback(self, cb):
        self.cbs.append(cb)


class _Client:
    def __init__(self, ready=True):
        self.ready, self.sent = ready, []

    def server_is_ready(self):
        return self.ready

    def send_goal_async(self, goal, feedback_callback=None):
        f = _Fut()
        self.sent.append(f)
        return f


class _Log:
    def __init__(self):
        self.lines = []

    def info(self, m): self.lines.append(m)
    warning = warn = error = info


def _fake_node(now=0.0, ready=True):
    from types import SimpleNamespace as NS
    from r2_nav.map_nav_node import MapNavNode
    mn = MapNav(CFG, backend="nav2"); mn.on_map(room_grid()); mn.on_mode("goto", True); mn.on_goal(0.0, 2.0, 1.0)
    clock = NS(now=lambda: NS(to_msg=lambda: 0))
    node = NS(mn=mn, goal_seq=0, goal_handle=None, unsent=None, pending_goal=None, first_try=-1e9, next_try=-1e9,
              send_error_logged=False, t=now, log=_Log())
    node._now = lambda: node.t
    node.get_logger = lambda: node.log
    node.get_clock = lambda: clock
    client = _Client(ready)
    goal = NS(pose=NS(header=NS(stamp=None)))
    node.nav2 = {"navigate_to_pose": (client, NS(Goal=lambda: goal)), "follow_waypoints": (client, NS(Goal=lambda: goal))}
    for name in ("_nav2_request", "_send_unsent", "_on_goal_response", "_on_result", "_on_feedback",
                 "_pose_stamped", "_check_unsent"):
        if hasattr(MapNavNode, name):
            setattr(node, name, getattr(MapNavNode, name).__get__(node))
    node._pose_stamped = lambda x, y, yaw: NS(header=NS(stamp=None))
    mn.step(0.0, (-2.0, -1.0, 0.0), "ok")             # the core has the goal out
    return node, client


def test_a_refused_goal_is_sent_again_after_a_second():
    from types import SimpleNamespace as NS
    node, client = _fake_node()
    node._nav2_request({"action": "navigate_to_pose", "pose": (2.0, 1.0)}, (-2.0, -1.0, 0.0))
    assert len(client.sent) == 1
    node._on_goal_response(node.goal_seq, _Fut(NS(accepted=False)))     # Nav2 still activating
    node._send_unsent(); assert len(client.sent) == 1                    # not before RESEND_S
    node.t = 1.1; node._send_unsent(); assert len(client.sent) == 2
    assert node.mn.goal is not None                                     # not given up


def test_a_refused_goal_is_not_sent_again_once_replaced_or_cancelled():
    from types import SimpleNamespace as NS
    node, client = _fake_node()
    node._nav2_request({"action": "navigate_to_pose", "pose": (2.0, 1.0)}, (-2.0, -1.0, 0.0))
    old = node.goal_seq
    node._nav2_request({"action": "cancel"}, (-2.0, -1.0, 0.0))         # /nav/cancel, a mode change, a new goal
    node._on_goal_response(old, _Fut(NS(accepted=False)))
    node.t = 2.0
    assert node.unsent is None


def test_a_goal_refused_for_30_s_is_given_up():
    from types import SimpleNamespace as NS
    node, client = _fake_node()
    node._nav2_request({"action": "navigate_to_pose", "pose": (2.0, 1.0)}, (-2.0, -1.0, 0.0))
    node.t = 31.0
    node._on_goal_response(node.goal_seq, _Fut(NS(accepted=False)))
    assert node.unsent is None and node.mn.goal is None and node.mn.dropped == "gave up"


def test_a_server_that_never_comes_up_is_nav2_not_available():
    node, client = _fake_node(ready=False)
    node._nav2_request({"action": "navigate_to_pose", "pose": (2.0, 1.0)}, (-2.0, -1.0, 0.0))
    node.t = 10.0; node._send_unsent(); assert node.unsent is not None and not client.sent
    node.t = 31.0; node._send_unsent()
    assert node.unsent is None and node.mn.dropped == "gave up: Nav2 not available"


def test_a_failing_send_is_logged_once_per_goal():
    node, client = _fake_node()
    node._nav2_request({"action": "navigate_to_pose", "pose": (2.0, 1.0)}, (-2.0, -1.0, 0.0))
    for k in range(5):
        node._on_goal_response(node.goal_seq, _Fut(exc=RuntimeError("boom")))
        node.t += 1.1; node._send_unsent()
    assert sum("boom" in line for line in node.log.lines) == 1


def test_nav2_cancel_in_patrol_without_a_route_does_not_hold_the_wander():
    mn = MapNav(CFG, backend="nav2"); mn.on_map(room_grid()); mn.on_mode("patrol", True)
    mn.on_cancel()                                        # classic Patrol: the wander goes on, as on light
    out = mn.step(0.0, (-2.0, -1.0, 0.0), "ok")
    assert not mn.held and out.state == "idle" and out.why == "no route"
    mn.on_route([(-2.0, 1.0), (2.0, -1.0)])               # a route set later is followed
    assert mn.step(0.2, (-2.0, -1.0, 0.0), "ok").request["action"] == "follow_waypoints"
