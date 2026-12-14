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


def test_the_match_tolerance_is_in_metres():
    from r2_nav.map_nav_node import match_tol_cells
    assert match_tol_cells(0.10) == 1                                  # Pi 4 maps: 10 cm, as before
    assert match_tol_cells(0.05) == 2                                  # Pi 5 and the sim: 10 cm too
    assert match_tol_cells(0.30) == 1                                  # never under one cell
