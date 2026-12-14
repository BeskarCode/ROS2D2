# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import json
import math
import os

from r2_nav.route_core import (MapStart, Patrol, SERIALIZE_OK, SERIALIZE_SERVICE, SERIALIZE_TYPE, list_maps, load_route,
                               keep_route, map_base, map_name_ok, parse_route, save_route)
from r2_nav.slam_plan import read_start, write_start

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


def test_the_start_of_mapping_is_recorded_once_and_saved_next_to_the_map(tmp_path):
    s = MapStart("mapping")
    for pose in (None, (math.nan, 0.0, 0.0), (-3.0, 0.0, 0.1), (5.0, 5.0, 0.0)):
        s.see(pose)
    assert s.pose == (-3.0, 0.0, 0.1)                      # the first valid one: where the map started
    s.save("casa", str(tmp_path))
    assert read_start(map_base("casa", str(tmp_path))) == (-3.0, 0.0, 0.1)


def test_a_mapping_with_no_start_leaves_no_old_start(tmp_path):
    write_start(map_base("casa", str(tmp_path)), (1.0, 1.0, 0.0))
    MapStart("mapping").save("casa", str(tmp_path))
    assert read_start(map_base("casa", str(tmp_path))) is None


def test_localizing_records_no_start_and_keeps_the_maps(tmp_path):
    write_start(map_base("casa", str(tmp_path)), (1.0, 1.0, 0.0))
    s = MapStart("localize")
    s.see((2.0, 2.0, 0.0))
    assert s.pose is None
    s.save("casa", str(tmp_path))
    assert read_start(map_base("casa", str(tmp_path))) == (1.0, 1.0, 0.0)


def test_a_route_set_while_localizing_is_saved_with_the_map(tmp_path):    # S11 I2
    d = str(tmp_path)
    assert keep_route("localize", "casa", [(1.0, 2.0), (3.0, 4.0)], d) == "route saved with casa"
    assert load_route("casa", d) == [(1.0, 2.0), (3.0, 4.0)]
    assert keep_route("localize", "casa", [], d) == "route saved with casa"     # cleared: cleared on disk too
    assert load_route("casa", d) == []


def test_a_route_is_kept_in_memory_only_while_mapping_or_with_no_map(tmp_path):
    d = str(tmp_path)
    for slam, name in (("mapping", "casa"), ("off", "casa"), ("localize", ""), ("localize", "../x")):
        assert keep_route(slam, name, [(1.0, 2.0)], d) is None
    assert os.listdir(d) == []


def test_a_route_that_cannot_be_written_says_so(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")                                # the maps folder is a file: no write
    note = keep_route("localize", "casa", [(1.0, 2.0)], str(blocker))
    assert note.startswith("route not saved with casa: ")
