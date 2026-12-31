# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""/api/runs: the automatic runs recorded in ~/r2_runs/ (run_recorder), for Setup -> Runs."""
import json

import pytest

from r2_web.runs_api import RunsApi

OLD, NEW = "20261224-101500_forward", "20261224-103005_patrol"


def make_run(root, rid, summary=True, recording=False, keep=False, mcap=b"MCAP" * 10):
    d = root / rid
    (d / "bag").mkdir(parents=True)
    (d / "bag" / "bag_0.mcap").write_bytes(mcap)
    if summary:
        mode = rid.split("_", 1)[1]
        (d / "summary.json").write_text(json.dumps({"header": {
            "mode": mode, "start": 1798100000.0, "duration_s": 12.4, "end_reason": "stick",
            "distance_m": 1.5, "sim": True, "last_why": "something ahead at 0.48 m"}, "series": {"t": [0.0]}, "events": []}))
    if recording:
        (d / "recording").write_text("")
    if keep:
        (d / "keep").write_text("")
    return d


@pytest.fixture
def api(tmp_path):
    make_run(tmp_path, OLD)
    make_run(tmp_path, NEW, keep=True)
    return RunsApi(str(tmp_path)), tmp_path


def test_list_is_newest_first_with_summary_fields(api):
    a, _ = api
    code, out = a.list()
    assert code == 200 and [r["id"] for r in out["runs"]] == [NEW, OLD]
    r = out["runs"][0]
    assert r["mode"] == "patrol" and r["duration_s"] == 12.4 and r["end_reason"] == "stick"
    assert r["distance_m"] == 1.5 and r["sim"] is True and r["keep"] is True and r["ready"] is True
    assert r["last_why"] == "something ahead at 0.48 m"
    total = sum(f.stat().st_size for f in (api[1] / NEW).rglob("*") if f.is_file())
    assert r["bytes"] == total and total > 40 and r["start"] == 1798100000.0   # the whole folder


def test_a_run_without_summary_is_listed_as_not_ready(api):
    a, root = api
    make_run(root, "20261224-110000_goto", summary=False, recording=True)
    r = a.list()[1]["runs"][0]
    assert r["id"] == "20261224-110000_goto" and r["ready"] is False and r["mode"] == "goto"
    assert a.summary("20261224-110000_goto")[0] == 404


def test_summary_returns_the_file(api):
    a, _ = api
    code, out = a.summary(OLD)
    assert code == 200 and out["header"]["mode"] == "forward"


def test_keep_creates_and_removes_the_keep_file(api):
    a, root = api
    assert a.keep(OLD, True) == (200, {"ok": True}) and (root / OLD / "keep").exists()
    assert a.keep(OLD, False) == (200, {"ok": True}) and not (root / OLD / "keep").exists()


def test_delete_removes_the_folder(api):
    a, root = api
    assert a.delete(OLD) == (200, {"ok": True}) and not (root / OLD).exists()


def test_the_run_being_recorded_cannot_be_deleted(api):
    a, root = api
    make_run(root, "20261224-110000_goto", summary=False, recording=True)
    code, out = a.delete("20261224-110000_goto")
    assert code == 409 and "recorded" in out["error"]
    assert (root / "20261224-110000_goto").exists()


def test_bad_ids_are_rejected(api):
    a, root = api
    (root.parent / "secret").mkdir(exist_ok=True)
    for bad in ("../secret", "x/y", "%2e%2e", "..", "", "20261224-103005_patrol/../.."):
        for call in (a.summary, a.bag_path, a.delete, lambda i: a.keep(i, True)):
            assert call(bad)[0] == 400, (bad, call)
    for call in (a.summary, a.bag_path, a.delete, lambda i: a.keep(i, True)):
        assert call("20261224-000000_forward")[0] == 404
    assert (root.parent / "secret").exists()


def test_bag_path_points_inside_the_run(api):
    a, root = api
    code, path = a.bag_path(OLD)
    assert code == 200 and path == str(root / OLD / "bag" / "bag_0.mcap")


def test_a_missing_root_is_an_empty_list(tmp_path):
    code, out = RunsApi(str(tmp_path / "nothing"), user=str(tmp_path / "none.yaml")).list()
    assert code == 200 and out["runs"] == [] and out["limits"]["max_runs"] == 50 and out["limits"]["runs"] == 0


from r2_web.runs_api import runs_route


def test_runs_route_splits_the_path():
    assert runs_route("/api/runs") == ("", "")
    assert runs_route("/api/runs/20261224-103005_patrol") == ("20261224-103005_patrol", "")
    assert runs_route("/api/runs/20261224-103005_patrol/bag") == ("20261224-103005_patrol", "bag")
    assert runs_route("/api/runs/x/keep") == ("x", "keep")
    assert runs_route("/api/runsx") is None and runs_route("/api/nav") is None
    assert runs_route("/api/runs/a/b/c") == ("a/b/c", "")        # not an action: all of it is the id, refused later


def test_the_server_wires_the_runs_routes():          # read as text, like the other wiring tests
    from pathlib import Path
    src = Path(__file__).parents[1].joinpath("r2_web/web_server_node.py").read_text(encoding="utf-8")
    assert "runs_route(" in src and "RunsApi(" in src and "_send_bag(" in src
    assert "GET  /api/runs" in src


def test_an_empty_bag_is_no_bag(tmp_path):
    """A run cut before anything was written leaves a 0-byte .mcap: no download for it."""
    make_run(tmp_path, OLD, mcap=b"")
    make_run(tmp_path, NEW)
    a = RunsApi(root=str(tmp_path))
    assert a.bag_path(OLD)[0] == 404
    runs = {r["id"]: r for r in a.list()[1]["runs"]}
    assert runs[OLD]["bag"] is False and runs[NEW]["bag"] is True


# ---------- how many runs are kept (max_runs, max_gb in recorder.yaml) ----------
IDS = [f"202612{d:02d}-100000_forward" for d in range(5, 0, -1)]      # newest first


@pytest.fixture
def lim(tmp_path):
    root = tmp_path / "runs"
    for rid in IDS:
        make_run(root, rid)
    default = tmp_path / "default.yaml"
    default.write_text("max_runs: 50   # the newest\nmax_gb: 5\n")
    user = tmp_path / "conf" / "recorder.yaml"
    return RunsApi(str(root), str(default), str(user)), root, user


def left(root):
    return sorted((p.name for p in root.iterdir()), reverse=True)


def test_the_list_says_the_limits_and_what_counts_for_them(lim):
    a, root, _ = lim
    (root / IDS[0] / "keep").write_text("")
    out = a.list()[1]
    one = next(r["bytes"] for r in out["runs"] if r["id"] == IDS[1])
    assert out["limits"] == {"max_runs": 50, "max_gb": 5, "runs": 4, "bytes": 4 * one, "kept": 1}


def test_limits_that_remove_nothing_are_saved_at_once(lim):
    a, root, user = lim
    assert a.set_limits({"max_runs": 20, "max_gb": 2.5}) == (200, {"ok": True, "removed": []})
    assert a.list()[1]["limits"]["max_runs"] == 20 and a.list()[1]["limits"]["max_gb"] == 2.5
    assert left(root) == IDS


def test_lower_limits_say_what_would_go_and_touch_nothing_until_confirmed(lim):
    a, root, user = lim
    (root / IDS[4] / "keep").write_text("")
    (root / IDS[3] / "recording").write_text("")                        # never one being recorded
    code, body = a.set_limits({"max_runs": 1, "max_gb": 5})
    assert code == 200 and body == {"ok": False, "would_remove": [IDS[1], IDS[2]]}
    assert left(root) == IDS and not user.exists()
    code, body = a.set_limits({"max_runs": 1, "max_gb": 5, "remove": body["would_remove"]})
    assert code == 200 and body == {"ok": True, "removed": [IDS[1], IDS[2]]}
    assert left(root) == [IDS[0], IDS[3], IDS[4]]


def test_only_what_was_confirmed_is_removed(lim):
    a, root, user = lim
    code, body = a.set_limits({"max_runs": 1, "max_gb": 5, "remove": [IDS[4]]})   # more would go now: ask again
    assert body == {"ok": False, "would_remove": IDS[1:]} and left(root) == IDS and not user.exists()


def test_bad_limits_are_refused(lim):
    a, root, user = lim
    for bad in ({}, [], {"max_runs": 0, "max_gb": 5}, {"max_runs": 1001, "max_gb": 5}, {"max_runs": 2.5, "max_gb": 5},
                {"max_runs": True, "max_gb": 5}, {"max_runs": 5, "max_gb": 0}, {"max_runs": 5, "max_gb": 51},
                {"max_runs": 5, "max_gb": "2"}, {"max_runs": 5, "max_gb": float("nan")},
                {"max_runs": 1, "max_gb": 5, "remove": "all"}):
        assert a.set_limits(bad)[0] == 400, bad
    assert not user.exists() and left(root) == IDS


def test_saving_keeps_the_rest_of_recorder_yaml(lim):
    a, _, user = lim
    user.parent.mkdir()
    user.write_text("# mine\nmin_free_gb: 3\nmax_runs: 40  # few\ntopics:\n  - /scan")
    assert a.set_limits({"max_runs": 30, "max_gb": 4})[0] == 200
    assert user.read_text() == "# mine\nmin_free_gb: 3\nmax_runs: 30\ntopics:\n  - /scan\nmax_gb: 4\n"
    user.write_text("max_runs: [")
    code, body = a.set_limits({"max_runs": 30, "max_gb": 4})
    assert code == 400 and "recorder.yaml" in body["error"] and user.read_text() == "max_runs: ["


def test_the_server_wires_the_limits():
    from pathlib import Path
    src = Path(__file__).parents[1].joinpath("r2_web/web_server_node.py").read_text(encoding="utf-8")
    assert '"/api/runs/limits"' in src and "runs.set_limits(" in src


def test_the_recording_by_its_own_name_and_by_parts():
    from r2_web.runs_api import byte_range
    rid = "20261224-103005_patrol"
    assert runs_route(f"/api/runs/{rid}/{rid}.mcap") == (rid, "bag")
    assert runs_route(f"/api/runs/{rid}/other.mcap") == (f"{rid}/other.mcap", "")
    assert byte_range(None, 100) is None and byte_range("bytes=0-1,5-6", 100) is None
    assert byte_range("bytes=5-1", 100) is None and byte_range("bytes=-", 100) is None
    assert byte_range("bytes=0-9", 100) == (0, 9) and byte_range("bytes=90-", 100) == (90, 99)
    assert byte_range("bytes=90-500", 100) == (90, 99) and byte_range("bytes=-10", 100) == (90, 99)
    assert byte_range("bytes=-500", 100) == (0, 99)
    assert byte_range("bytes=100-", 100) is False and byte_range("bytes=-0", 100) is False


def test_the_goals_keep_the_runs_whose_recording_is_gone(tmp_path):
    import json
    (tmp_path / "log.json").write_text(json.dumps({OLD: {"mode": "forward", "start": 1.0, "s": 90, "m": 12},
                                                   NEW: {"mode": "forward", "start": None, "s": 5, "m": 1}}), encoding="utf-8")
    code, out = RunsApi(str(tmp_path)).goals()
    assert code == 200 and out["runs"] == [{"id": OLD, "mode": "forward", "start": 1.0, "s": 90, "m": 12, "here": False}]
    assert RunsApi(str(tmp_path / "none")).goals() == (200, {"runs": []})
