# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""run_recorder without ROS: a fake `ros2 bag` process, a fake clock and a fake disk."""
import json
import os
import signal

from r2_nav.run_recorder_node import Recorder, load_config

GB = 1024 ** 3


class FakeProc:
    def __init__(self, cmd):
        self.cmd, self.signals, self.code = cmd, [], None
        os.makedirs(cmd[cmd.index("-o") + 1], exist_ok=True)       # ros2 bag makes its folder

    def poll(self):
        return self.code

    def send_signal(self, sig):
        self.signals.append(sig)
        self.code = 0

    def wait(self, timeout=None):
        return self.code if self.code is not None else 0


class Rig:
    def __init__(self, tmp, free=100 * GB, **cfg):
        self.procs, self.summaries, self.t = [], [], 1_798_100_000.0
        self.free = free
        base = {"root": str(tmp / "runs"), "topics": ["/r2/mode", "/nav/state"], "regex": "^/range/.*",
                "max_runs": 50, "max_gb": 5, "min_free_gb": 2}
        base.update(cfg)
        self.rec = Recorder(base, launch=self._launch, now=lambda: self.t, free_bytes=lambda p: self.free,
                            summarize_later=lambda d, meta: self.summaries.append((d, dict(meta))))

    def _launch(self, cmd):
        p = FakeProc(cmd)
        self.procs.append(p)
        return p


def test_mode_on_launches_ros2_bag_with_the_topics(tmp_path):
    rig = Rig(tmp_path)
    rig.rec.on_mode("forward", "")
    cmd = rig.procs[0].cmd
    assert cmd[:6] == ["ros2", "bag", "record", "-s", "mcap", "-o"]
    out = cmd[6]
    assert out.endswith(os.path.join("_forward", "bag")) and os.path.basename(os.path.dirname(out)).endswith("_forward")
    assert cmd[cmd.index("--topics") + 1:cmd.index("--topics") + 3] == ["/r2/mode", "/nav/state"]
    assert cmd[cmd.index("--regex") + 1] == "^/range/.*"
    assert cmd[cmd.index("--node-name") + 1] == "run_recorder_bag"
    assert os.path.exists(os.path.join(os.path.dirname(out), "recording"))


def test_mode_off_stops_it_with_sigint_and_summarizes(tmp_path):
    rig = Rig(tmp_path)
    rig.rec.on_mode("forward", "")
    run_dir = os.path.dirname(rig.procs[0].cmd[6])
    rig.t += 12
    rig.rec.on_mode("", "stick")
    assert rig.procs[0].signals == [signal.SIGINT]
    (d, meta), = rig.summaries
    assert d == run_dir and meta["mode"] == "forward" and meta["end_reason"] == "stick"
    assert "recorder_error" not in meta


def test_switch_closes_and_opens(tmp_path):
    rig = Rig(tmp_path)
    rig.rec.on_mode("forward", "")
    rig.t += 1
    rig.rec.on_mode("patrol", "")
    assert len(rig.procs) == 2 and rig.procs[0].signals == [signal.SIGINT]
    assert rig.summaries[0][1]["end_reason"] == "switched"
    assert rig.procs[1].cmd[6].endswith(os.path.join("_patrol", "bag"))


def test_no_launch_below_2_gb_and_the_summary_says_why(tmp_path):
    rig = Rig(tmp_path, free=2 * GB - 1)
    rig.rec.on_mode("forward", "")
    assert rig.procs == []
    rig.rec.on_mode("", "button")
    (d, meta), = rig.summaries
    assert "free" in meta["recorder_error"] and meta["mode"] == "forward"
    assert os.path.isdir(d)                          # the run is listed, with why nothing was recorded


def test_a_bag_process_that_dies_is_noted_and_nothing_raises(tmp_path):
    rig = Rig(tmp_path)
    rig.rec.on_mode("forward", "")
    rig.procs[0].code = 1                            # ros2 bag exited by itself
    rig.rec.check()
    rig.rec.check()
    rig.rec.on_mode("", "stick")
    (d, meta), = rig.summaries
    assert meta["recorder_error"] == "ros2 bag exited with 1"
    assert rig.procs[0].signals == []                # nothing to stop any more
    rig.rec.on_mode("patrol", "")                    # still works afterwards
    assert len(rig.procs) == 2


def test_old_runs_are_removed_after_a_run(tmp_path):
    rig = Rig(tmp_path, max_runs=2)
    root = tmp_path / "runs"
    for name in ("20261201-100000_forward", "20261202-100000_forward", "20261203-100000_patrol"):
        (root / name).mkdir(parents=True)
        (root / name / "summary.json").write_text("{}")
    (root / "20261201-100000_forward" / "keep").write_text("")
    rig.rec.on_mode("goto", "")
    rig.rec.on_mode("", "stick")
    rig.rec.trim()
    left = sorted(os.listdir(root))
    assert "20261201-100000_forward" in left           # kept
    assert "20261202-100000_forward" not in left       # the oldest not kept goes
    assert len(left) == 3


def test_a_stale_recording_marker_is_cleared_at_start(tmp_path):
    root = tmp_path / "runs" / "20261201-100000_forward"
    root.mkdir(parents=True)
    (root / "recording").write_text("")
    Rig(tmp_path)
    assert not (root / "recording").exists()


def test_user_config_replaces_keys(tmp_path):
    default = tmp_path / "recorder.yaml"
    default.write_text("topics: [/a, /b]\nroot: ~/r2_runs\nmax_runs: 50\nmax_gb: 5\nmin_free_gb: 2\nregex: ''\n")
    user = tmp_path / "user.yaml"
    user.write_text("max_runs: 10\n")
    cfg = load_config(str(default), str(user))
    assert cfg["max_runs"] == 10 and cfg["topics"] == ["/a", "/b"]
    assert cfg["root"] == os.path.expanduser("~/r2_runs")
    assert load_config(str(default), str(tmp_path / "missing.yaml"))["max_runs"] == 50


def test_the_default_config_lists_the_spec_topics():
    from pathlib import Path
    import yaml
    cfg = yaml.safe_load(Path(__file__).parents[1].joinpath("config/recorder.yaml").read_text(encoding="utf-8"))
    for t in ("/scan", "/odom", "/odom_rf2o", "/imu/data", "/nav/state", "/foot/loop", "/mega/tx", "/mega/log",
              "/r2/mode", "/r2/auto_mode/reason", "/foot/cmd_vel", "/tf", "/tf_static", "/sim/world",
              "/wander/heading", "/wander/hold", "/nav/route", "/map_nav/localized"):          # replay_core needs these
        assert t in cfg["topics"], t
    assert "/ranges" not in cfg["topics"] and "/scan_raw" not in cfg["topics"]
    assert cfg["regex"] == "^/range/.*"
    json.dumps(cfg)


def test_two_runs_in_one_second_get_their_own_folders(tmp_path):
    rig = Rig(tmp_path)
    rig.rec.on_mode("forward", "")
    rig.rec.on_mode("", "stick")
    rig.rec.on_mode("forward", "")                   # same mode, same second
    a, b = (os.path.basename(os.path.dirname(p.cmd[6])) for p in rig.procs)
    assert a != b and a.endswith("_forward") and b.endswith("_forward")
    from r2_nav.run_core import valid_run_id
    assert valid_run_id(a) and valid_run_id(b)


def test_bag_args_reads_the_command_back():
    from r2_nav.run_recorder_node import bag_args
    cmd = ["ros2", "bag", "record", "-s", "mcap", "-o", "/r/x/bag", "--topics", "/a", "/b",
           "--regex", "^/range/.*", "--node-name", "run_recorder_bag"]
    assert bag_args(cmd) == ("/r/x/bag", ["/a", "/b"], "^/range/.*", "run_recorder_bag")
    assert bag_args(["ros2", "bag", "record", "-s", "mcap", "-o", "/o", "--topics", "/a", "--node-name", "n"]) == \
        ("/o", ["/a"], "", "n")


def test_the_default_config_records_in_process():
    from pathlib import Path
    import yaml
    cfg = yaml.safe_load(Path(__file__).parents[1].joinpath("config/recorder.yaml").read_text(encoding="utf-8"))
    assert cfg["in_process"] is True


def test_a_bag_that_cannot_start_is_noted_and_nothing_raises(tmp_path):
    rig = Rig(tmp_path)

    def broken(cmd):
        raise RuntimeError("failed to initialize rcl")
    rig.rec.launch = broken
    rig.rec.on_mode("forward", "")
    rig.rec.on_mode("", "stick")
    (d, meta), = rig.summaries
    assert "failed to initialize rcl" in meta["recorder_error"]


def test_the_node_is_cheap_at_rest():                 # measured 2.4 % on the Pi 4 with a 10 Hz timer
    from pathlib import Path
    src = Path(__file__).parents[1].joinpath("r2_nav/run_recorder_node.py").read_text(encoding="utf-8")
    assert "create_timer(0.1" not in src
    assert "from r2_nav.spin import spin" in src and "create_timer(OFF_DELAY_S" in src


def test_a_run_cut_short_by_a_power_off_gets_its_summary_at_the_next_start(tmp_path):
    """The battery went mid-run: the folder has a bag and "recording", no summary.json. The console
    would show it as "recording…" for ever; at the next start it is summarized, with the reason."""
    root = tmp_path / "runs"
    cut = root / "20261224-100000_forward"
    (cut / "bag").mkdir(parents=True)
    (cut / "recording").write_text("")
    done = root / "20261224-090000_patrol"
    done.mkdir()
    (done / "summary.json").write_text("{}")
    rig = Rig(tmp_path)
    assert rig.rec.recover() == ["20261224-100000_forward"]
    assert [os.path.basename(d) for d, _ in rig.summaries] == ["20261224-100000_forward"]
    meta = rig.summaries[0][1]
    assert meta["mode"] == "forward" and meta["end_reason"] == "power off"
    assert "recorder_error" in meta


def test_write_summary_reads_the_bag_as_it_goes_and_keeps_what_came_before_a_cut(tmp_path):
    """A bag cut short by a power off opens, gives some messages, then fails: those messages still make
    the summary. And the bag is read as it goes (an hour of /scan never all in memory on the Pi 4)."""
    import json
    from r2_nav.run_recorder_node import write_summary
    run = tmp_path / "20261224-100000_forward"
    (run / "bag").mkdir(parents=True)
    seen = []

    def read(_path):
        for i in range(3):
            seen.append(i)
            yield "/foot/loop", 100.0 + i * 0.2, {"data": json.dumps({"want": 0.2, "seen": 0.18, "warning": ""})}
        raise RuntimeError("truncated chunk")

    reads = read(str(run / "bag"))
    write_summary(str(run), {"mode": "forward", "end_reason": "power off"}, lambda p: reads)
    out = json.loads((run / "summary.json").read_text())
    assert seen == [0, 1, 2]
    assert out["series"]["v_want"] and max(v for v in out["series"]["v_want"] if v is not None) > 0.1
    assert "truncated chunk" in out["header"]["recorder_error"]


MAGIC = b"\x89MCAP0\r\n"


def test_a_complete_mcap_starts_and_ends_with_its_magic(tmp_path):
    from r2_nav.run_recorder_node import mcap_complete
    good, cut, empty = tmp_path / "g.mcap", tmp_path / "c.mcap", tmp_path / "e.mcap"
    good.write_bytes(MAGIC + b"records" + MAGIC)
    cut.write_bytes(MAGIC + b"records cut by a SIGKILL")
    empty.write_bytes(b"")
    assert mcap_complete(str(good)) and not mcap_complete(str(cut)) and not mcap_complete(str(empty))
    assert not mcap_complete(str(tmp_path / "missing.mcap"))


def test_a_bag_left_without_its_end_is_repaired_at_the_next_start(tmp_path):
    """Lichtblick (libmcap) refuses a .mcap with no footer: a run killed mid-recording (SIGKILL,
    2026-12-24 on the Pi 5) was summarized but its bag stayed cut. At start it is rewritten."""
    root = tmp_path / "runs"
    for rid, data in (("20261224-120117_forward", MAGIC + b"cut"), ("20261224-110528_forward", MAGIC + b"ok" + MAGIC),
                      ("20261224-115857_forward", b"")):
        (root / rid / "bag").mkdir(parents=True)
        (root / rid / "bag" / "bag_0.mcap").write_bytes(data)
        (root / rid / "summary.json").write_text("{}")
    rig = Rig(tmp_path)
    repaired = []
    rig.rec.repair_later = repaired.append
    assert rig.rec.recover() == []
    assert repaired == [str(root / "20261224-120117_forward" / "bag")]     # not the good one, nor the empty one


def test_new_limits_count_without_restarting(tmp_path):
    rig = Rig(tmp_path, max_runs=50)
    root = tmp_path / "runs"
    for day in (1, 2, 3):
        (root / f"2026120{day}-100000_forward").mkdir(parents=True)
    assert rig.rec.trim() == []
    rig.rec.reload = lambda: {"max_runs": 1, "max_gb": 5}      # saved from the console meanwhile
    assert rig.rec.trim() == ["20261202-100000_forward", "20261201-100000_forward"]
    def broken():
        raise OSError("half written")
    rig.rec.reload = broken
    assert rig.rec.trim() == []                                # the ones it started with


def test_a_simulator_run_cut_short_stays_the_simulators_when_the_droid_starts(tmp_path):
    """ROS2D2 went from the simulator to the real droid before the run had its summary: it must not count
    in R2's totals."""
    rig = Rig(tmp_path)
    rig.rec.sim = True
    rig.rec.on_mode("forward", "")
    after = Rig(tmp_path)                       # started again, now with the real droid
    after.rec.recover()
    assert after.summaries[0][1]["sim"] is True
