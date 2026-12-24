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
    assert RunsApi(str(tmp_path / "nothing")).list() == (200, {"runs": []})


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
