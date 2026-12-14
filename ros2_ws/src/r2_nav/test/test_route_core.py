# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import json

from r2_nav.route_core import (Patrol, SERIALIZE_OK, SERIALIZE_SERVICE, SERIALIZE_TYPE, list_maps, load_route,
                               map_base, map_name_ok, parse_route, save_route)

A, B, C = (0.0, 0.0), (1.0, 0.0), (1.0, 1.0)


def test_loops_in_order():
    p = Patrol()
    p.set([A, B, C])
    assert p.current() == A
    assert [p.after("arrived") for _ in range(4)] == [B, C, A, B]


def test_a_point_it_cannot_reach_is_skipped():
    p = Patrol()
    p.set([A, B, C])
    assert p.after("gave up") == B
    assert p.after("arrived") == C          # arriving resets the count


def test_none_reachable_stops():
    p = Patrol()
    p.set([A, B])
    assert p.after("gave up") == B
    assert p.after("gave up") is None
    assert p.current() is None


def test_empty_route():
    p = Patrol()
    p.set([])
    assert p.current() is None and p.after("arrived") is None


def test_single_point_repeats():
    p = Patrol()
    p.set([B])
    assert p.after("arrived") == B


def test_other_states_keep_the_point():
    p = Patrol()
    p.set([A, B])
    assert p.after("going") == A


def test_parse_route():
    assert parse_route("[[0, 0], [1.5, -2]]") == [(0.0, 0.0), (1.5, -2.0)]
    assert parse_route("[]") == []
    for bad in ("nope", "[[1]]", '[["a", 1]]', "{}", "[[1, 2, 3]]"):
        assert parse_route(bad) is None


def test_parse_route_rejects_booleans_and_nan():
    for bad in ("[[true, 1]]", "[[NaN, 1]]", "[[1, Infinity]]"):
        assert parse_route(bad) is None


def test_route_too_long_is_refused():
    assert parse_route(json.dumps([[0, 0]] * 51)) is None
    assert len(parse_route(json.dumps([[0, 0]] * 50))) == 50


def test_map_helpers_are_slam_plans():
    from r2_nav import slam_plan
    assert map_name_ok is slam_plan.map_name_ok and map_base is slam_plan.map_base


def test_the_map_is_saved_with_serialize_map():
    assert (SERIALIZE_SERVICE, SERIALIZE_TYPE, SERIALIZE_OK) == (
        "/slam_toolbox/serialize_map", "slam_toolbox/srv/SerializePoseGraph", 0)


def test_list_maps_needs_both_files_and_routes_round_trip(tmp_path):
    for f in ("a.posegraph", "a.data", "b.posegraph"):
        (tmp_path / f).write_text("x")
    assert list_maps(str(tmp_path)) == ["a"]
    save_route("a", [(1.0, 2.0)], str(tmp_path))
    assert load_route("a", str(tmp_path)) == [(1.0, 2.0)]
    assert load_route("zz", str(tmp_path)) == []
