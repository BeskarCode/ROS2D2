# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""run_core: when an automatic run starts and stops, its id, and which old runs go."""
import json
import shutil
import time

from r2_nav.run_core import MIN_FREE_BYTES, RunNow, RunTracker, can_record, read_log, run_id, to_delete, totals, update_log, valid_run_id

GB = 1024 ** 3


def test_a_mode_on_starts_a_run_and_off_stops_it():
    t = RunTracker()
    assert t.mode("forward", 1.0) == [("start", "forward")]
    assert t.mode("", 9.0, "stick") == [("stop", "stick")]


def test_switching_modes_closes_one_run_and_opens_another():
    t = RunTracker()
    t.mode("forward", 1.0)
    assert t.mode("patrol", 5.0) == [("stop", "switched"), ("start", "patrol")]


def test_a_repeated_value_does_nothing():
    t = RunTracker()
    assert t.mode("", 0.0) == []                 # latched "" at start: nothing was running
    t.mode("forward", 1.0)
    assert t.mode("forward", 2.0) == []
    t.mode("", 3.0, "button")
    assert t.mode("", 4.0, "button") == []


def test_off_with_reason_keeps_the_reason():
    t = RunTracker()
    t.mode("goto", 1.0)
    assert t.mode("", 2.0, "disconnected") == [("stop", "disconnected")]


def test_run_id_format():
    wall = time.mktime((2026, 12, 24, 10, 30, 5, 0, 0, -1))
    assert run_id("forward", wall) == "20261224-103005_forward"


def test_valid_run_id_rejects_paths():
    assert valid_run_id("20261224-103005_forward")
    for bad in ("../x", "a/b", "20261224-103005_forward/..", "", "20261224-103005_Forward",
                "20261224-103005_forward\\x", None, 7):
        assert not valid_run_id(bad), bad


def _runs(n, size=1, keep=()):
    return [{"id": f"r{i:03d}", "bytes": size, "keep": f"r{i:03d}" in keep} for i in range(n)]   # newest first


def test_retention_keeps_50_newest():
    assert to_delete(_runs(53)) == ["r050", "r051", "r052"]
    assert to_delete(_runs(50)) == []


def test_retention_by_size():
    runs = _runs(10, size=GB)                     # 10 GB, limit 5 GB: the 5 oldest go
    assert to_delete(runs) == ["r005", "r006", "r007", "r008", "r009"]


def test_kept_runs_are_never_deleted():
    runs = _runs(53, keep=("r051",))
    gone = to_delete(runs)
    assert "r051" not in gone and gone == ["r050", "r052"]


def test_no_recording_below_2_gb():
    assert MIN_FREE_BYTES == 2 * GB
    assert not can_record(2 * GB - 1)
    assert can_record(2 * GB)


def test_limits_come_from_the_config_and_a_bad_value_is_the_default():
    from r2_nav.run_core import limits
    assert limits({"max_runs": 20, "max_gb": 1.5}) == (20, 1.5)
    assert limits({}) == (50, 5)
    for bad in ("many", None, True, -1, float("nan"), float("inf"), [3]):
        assert limits({"max_runs": bad, "max_gb": bad}) == (50, 5)


def _run(root, rid, **header):
    (root / rid).mkdir()
    (root / rid / "summary.json").write_text(json.dumps({"header": header}), encoding="utf-8")


def test_the_totals_keep_what_was_driven_in_runs_removed_since(tmp_path):
    _run(tmp_path, "20261231-122413_forward", mode="forward", start=1.0, duration_s=284.0, distance_m=42.1)
    _run(tmp_path, "20261231-140719_patrol", mode="patrol", start=2.0, duration_s=60.0, distance_m=10.0)
    _run(tmp_path, "20261231-150000_forward", mode="forward", start=3.0, duration_s=99.0, distance_m=99.0, sim=True)
    (tmp_path / "20261231-160000_forward").mkdir()                       # still being recorded
    update_log(tmp_path)
    shutil.rmtree(tmp_path / "20261231-122413_forward")
    t = totals(update_log(tmp_path))
    assert (t["runs"], t["s"], t["m"], t["longest_s"]) == (2, 344.0, 52.1, 284.0)
    assert t["modes"]["forward"]["m"] == 42.1 and t["modes"]["patrol"]["runs"] == 1
    assert update_log(tmp_path) == read_log(tmp_path)                    # counted once


def test_a_broken_log_or_none_counts_nothing(tmp_path):
    assert totals(read_log(tmp_path)) == {"runs": 0, "s": 0, "m": 0, "longest_s": 0, "longest_m": 0, "modes": {}}
    (tmp_path / "log.json").write_text("{", encoding="utf-8")
    assert read_log(tmp_path) == {}


def test_the_run_of_now_counts_time_and_distance_and_the_last_one_stays():
    r = RunNow()
    see = lambda t: json.loads(r.json(t))
    r.at(5, 5)
    assert see(3) == {"on": False, "mode": "", "s": 0.0, "m": 0.0} and not r.mode("", 3)
    assert r.mode("forward", 10) and not r.mode("forward", 11)
    for p in ((5, 5), (5, 8), (9, 8)):                                  # where it was before does not count
        r.at(*p)
    assert see(70) == {"on": True, "mode": "forward", "s": 60.0, "m": 7.0}
    assert r.mode("", 75)
    r.at(20, 20)                                                        # by hand: not of the run
    assert see(500) == {"on": False, "mode": "forward", "s": 65.0, "m": 7.0}
    assert r.mode("patrol", 600) and see(601) == {"on": True, "mode": "patrol", "s": 1.0, "m": 0.0}
