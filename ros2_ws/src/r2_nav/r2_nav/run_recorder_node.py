# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""run_recorder: every automatic run recorded, by itself, for Setup -> Runs and to replay on a PC.

  in   /r2/mode               std_msgs/String  (latched) the mode on, "" when off
  in   /r2/auto_mode/reason   std_msgs/String  (latched) why it went off (the bridge sends it just after "")

A mode on starts a bag (rosbag2_py in this process; `ros2 bag record -s mcap` with in_process: false) with the topics of config/recorder.yaml (+ the user's
~/.config/ros2d2/recorder.yaml) into ~/r2_runs/<YYYYMMDD-HHMMSS_mode>/bag/; a mode off (half a
second later, so the reason arrives and is in the bag too) stops it. Then, in a thread at
low priority, the bag is read (bag_reader) and summarized (run_summary) into summary.json, and the
oldest runs go (run_core.to_delete: 50 runs, 5 GB, or what Setup -> Runs saved; kept ones never). "recording" in the run's folder
marks it as not finished (the console will not delete it). With less than 2 GB free nothing is
recorded and the run's summary says why; a `ros2 bag` that dies is noted the same way.
The recorder is its own process: a slow disk never holds up the navigation."""
import json
import os
import shutil
import signal
import socket
import threading
import time

import yaml

from r2_nav.run_core import RunTracker, can_record, limits, run_id, to_delete, update_log, valid_run_id

GB = 1024 ** 3
OFF_DELAY_S = 0.5               # a mode off waits this long for /r2/auto_mode/reason
USER_CONFIG = os.path.expanduser("~/.config/ros2d2/recorder.yaml")


def load_config(default_path, user_path=USER_CONFIG):
    with open(default_path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    try:
        with open(user_path, encoding="utf-8") as f:
            cfg.update(yaml.safe_load(f) or {})
    except (OSError, yaml.YAMLError):
        pass
    cfg["root"] = os.path.expanduser(cfg.get("root", "~/r2_runs"))
    return cfg


def bag_args(cmd):
    """The `ros2 bag record` command Recorder builds -> (output, topics, regex, node name), for the
    in-process recorder (the command stays the one description of what is recorded)."""
    out, topics, regex, name, key = "", [], "", "", None
    for a in cmd[3:]:
        if a.startswith("-"):
            key = a
            continue
        if key == "-o":
            out = a
        elif key == "--topics":
            topics.append(a)
        elif key == "--regex":
            regex = a
        elif key == "--node-name":
            name = a
    return out, topics, regex, name


class InProcessBag:
    """A bag written by rosbag2_py in this process, with the process-like face Recorder expects
    (poll, send_signal, wait). Measured 2026-12-24: first message 0.22 s after the start on the Pi 4
    (0.08 s on the Pi 5), against 2.3 s for a `ros2 bag record` process (the ros2 command's start)."""

    def __init__(self, cmd):
        import rosbag2_py
        out, topics, regex, name = bag_args(cmd)
        ro = rosbag2_py.RecordOptions()
        ro.topics = topics
        ro.regex = regex
        ro.disable_keyboard_controls = True
        self.rec = rosbag2_py.Recorder(rosbag2_py.StorageOptions(uri=out, storage_id="mcap"), ro, "warn", name)
        self.code = None
        self.rec.start_spin()
        self.rec.record()

    def poll(self):
        return self.code

    def send_signal(self, _sig):
        if self.code is None:
            self.rec.stop()
            self.rec.stop_spin()
            self.code = 0

    def wait(self, timeout=None):
        return self.code

    def kill(self):
        self.send_signal(None)


def version():
    try:
        with open(os.path.expanduser("~/r2_ws/VERSION"), encoding="utf-8") as f:
            for line in f:
                if line.startswith("commit="):
                    return line.split("=", 1)[1].strip()
    except OSError:
        pass
    return ""


MCAP_MAGIC = b"\x89MCAP0\r\n"


def mcap_complete(path):
    """A .mcap that was closed: its magic at the start and at the end (a recorder killed mid-run
    leaves no footer, and libmcap readers such as Lichtblick refuse the file)."""
    try:
        with open(path, "rb") as f:
            head = f.read(8)
            f.seek(0, os.SEEK_END)
            if f.tell() < 16:
                return False
            f.seek(-8, os.SEEK_END)
            return head == MCAP_MAGIC and f.read(8) == MCAP_MAGIC
    except OSError:
        return False


class Recorder:
    """The recorder's work, without ROS: launch(cmd) starts `ros2 bag` and returns a process (poll,
    send_signal, wait); summarize_later(run_dir, meta) makes summary.json, after the bag is closed."""

    def __init__(self, cfg, launch, now, free_bytes, summarize_later, sim=False, repair_later=None, reload=None,
                 lidar=None):
        self.lidar = lidar or (lambda: None)     # () -> {"x", "y", "yaw"} of the lidar on R2 now (the run's own top view needs it)
        self.reload = reload            # () -> recorder.yaml as it is now: the limits may have been changed in the console
        self.cfg, self.launch, self.now = cfg, launch, now
        self.repair_later = repair_later      # (bag_dir): rewrite a bag left without its end
        self.free_bytes, self.summarize_later, self.sim = free_bytes, summarize_later, sim
        self.root = cfg["root"]
        self.tracker = RunTracker()
        self.cur = None                       # {"dir", "proc", "meta"} of the run being recorded
        os.makedirs(self.root, exist_ok=True)
        self.left = {}                         # {run id: "sim" or "real"} of the runs cut short
        for rid in os.listdir(self.root):      # a recorder that died mid-run left its marker
            mark = os.path.join(self.root, rid, "recording")
            if valid_run_id(rid) and os.path.exists(mark):
                with open(mark) as f:
                    self.left[rid] = f.read()
                os.remove(mark)

    def recover(self):
        """At start: a run cut short (the battery went, or the recorder died) has its "recording"
        marker and no summary.json. Summarized now, so the console does not show it as recording
        for ever. Call once, before any mode."""
        out = []
        for rid in sorted(os.listdir(self.root)):
            path = os.path.join(self.root, rid)
            if not valid_run_id(rid) or not os.path.isdir(path):
                continue
            if os.path.exists(os.path.join(path, "summary.json")):
                self._repair_if_cut(os.path.join(path, "bag"))
                continue
            meta = {"mode": rid.split("_", 1)[1], "version": version(), "host": socket.gethostname(),
                    "sim": {"sim": True, "real": False}.get(self.left.get(rid), bool(self.sim)),
                    "end_reason": "power off", "lidar": self.lidar(),
                    "recorder_error": "the run was cut short (power off or the recorder stopped): "
                                      "summarized at the next start"}
            self.summarize_later(path, meta)
            out.append(rid)
        return out

    def _repair_if_cut(self, bag_dir):
        """A summarized run whose .mcap has no end (the recorder was killed): rewritten, so it
        opens in Lichtblick too. An empty one has nothing to save."""
        try:
            names = [n for n in os.listdir(bag_dir) if n.endswith(".mcap")]
        except OSError:
            return
        cut = [n for n in names if os.path.getsize(os.path.join(bag_dir, n)) > 0
               and not mcap_complete(os.path.join(bag_dir, n))]
        if cut and self.repair_later:
            self.repair_later(bag_dir)

    def command(self, bag_dir):
        cmd = ["ros2", "bag", "record", "-s", "mcap", "-o", bag_dir, "--topics", *self.cfg.get("topics", [])]
        if self.cfg.get("regex"):
            cmd += ["--regex", self.cfg["regex"]]
        return cmd + ["--node-name", "run_recorder_bag"]

    def on_mode(self, value, reason=""):
        for action, arg in self.tracker.mode(value, self.now(), reason):
            if action == "stop":
                self._stop(arg)
            else:
                self._start(arg)

    def _start(self, mode):
        wall = self.now()
        stamp = wall
        run_dir = os.path.join(self.root, run_id(mode, stamp))
        while os.path.exists(run_dir):        # two runs in one second: the next free second, never a shared folder
            stamp += 1
            run_dir = os.path.join(self.root, run_id(mode, stamp))
        os.makedirs(run_dir)
        meta = {"mode": mode, "version": version(), "host": socket.gethostname(), "sim": bool(self.sim),
                "recorder_start": wall, "lidar": self.lidar()}
        self.cur = {"dir": run_dir, "proc": None, "meta": meta}
        free = self.free_bytes(self.root)
        if not can_record(free):
            meta["recorder_error"] = (f"only {free / GB:.1f} GB free on the card: nothing recorded "
                                      f"(needs {self.cfg.get('min_free_gb', 2)} GB)")
            return
        with open(os.path.join(run_dir, "recording"), "w") as f:    # cut short, it is summarized at another start,
            f.write("sim" if self.sim else "real")                  # perhaps with ROS2D2 in the other mode
        try:
            self.cur["proc"] = self.launch(self.command(os.path.join(run_dir, "bag")))
        except Exception as e:                 # OSError (the process) or RuntimeError (rosbag2_py)
            meta["recorder_error"] = f"the bag did not start: {e}"

    def check(self):
        """Every second: a `ros2 bag` that exited by itself is noted (once)."""
        if not self.cur or not self.cur["proc"]:
            return
        code = self.cur["proc"].poll()
        if code is not None:
            self.cur["meta"]["recorder_error"] = f"ros2 bag exited with {code}"
            self.cur["proc"] = None

    def _stop(self, reason):
        cur, self.cur = self.cur, None
        if not cur:
            return
        proc = cur["proc"]
        if proc and proc.poll() is None:
            proc.send_signal(signal.SIGINT)
            try:
                proc.wait(10)
            except Exception:                  # subprocess.TimeoutExpired: it would not close the bag
                kill = getattr(proc, "kill", None)
                if kill:
                    kill()
                cur["meta"]["recorder_error"] = "ros2 bag did not stop in 10 s: killed"
        cur["meta"]["end_reason"] = reason or "unknown"
        cur["meta"]["recorder_end"] = self.now()
        self.summarize_later(cur["dir"], cur["meta"])

    def trim(self):
        """The oldest runs out (never the one being recorded, never a kept one); first they go in the log, for the totals."""
        try:
            update_log(self.root)
        except OSError:                        # no totals is no reason to lose the runs: none removed this time
            return []
        try:
            ids = sorted((n for n in os.listdir(self.root) if valid_run_id(n) and os.path.isdir(os.path.join(self.root, n))),
                         reverse=True)
        except OSError:
            return []
        busy = os.path.basename(self.cur["dir"]) if self.cur else None
        runs = []
        for rid in ids:
            if rid == busy:
                continue
            path = os.path.join(self.root, rid)
            runs.append({"id": rid, "keep": os.path.exists(os.path.join(path, "keep")), "bytes": _size(path)})
        try:
            cfg = self.reload() if self.reload else self.cfg
        except Exception:                      # a file half edited: the limits it started with
            cfg = self.cfg
        max_runs, max_gb = limits(cfg)
        gone = to_delete(runs, max_runs, max_gb * GB)
        for rid in gone:
            shutil.rmtree(os.path.join(self.root, rid), ignore_errors=True)
        return gone


def _size(path):
    total = 0
    for base, _, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(base, f))
            except OSError:
                pass
    return total


def write_summary(run_dir, meta, read):
    """summary.json from the run's bag (read: path -> messages); an unreadable bag still gives one."""
    from r2_nav.run_summary import summarize
    bag = os.path.join(run_dir, "bag")
    failed = []

    def messages():
        """Read as it goes (an hour of /scan never all in memory); a bag cut short (power off) gives
        what it has up to the cut."""
        if not os.path.isdir(bag):
            return
        try:
            yield from read(bag)
        except Exception as e:
            failed.append(e)

    out = summarize(messages(), meta)
    if failed:
        out["header"]["recorder_error"] = (meta.get("recorder_error") + "; " if meta.get("recorder_error") else "") + \
            f"the bag could not be read to the end: {failed[0]}"
    tmp = os.path.join(run_dir, "summary.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(out, f, allow_nan=False, separators=(",", ":"))
    os.replace(tmp, os.path.join(run_dir, "summary.json"))
    mark = os.path.join(run_dir, "recording")
    if os.path.exists(mark):
        os.remove(mark)


def main(args=None):
    import subprocess

    import rclpy
    from ament_index_python.packages import get_package_share_directory
    from rclpy.node import Node
    from rclpy.qos import DurabilityPolicy, QoSProfile
    from std_msgs.msg import String

    from r2_nav.bag_reader import read_bag, repair_bag
    from r2_nav.spin import spin
    import rosbag2_py  # noqa: F401  (loaded once here, 0.8 s on the Pi 4, not when a mode starts)

    class RunRecorderNode(Node):
        def __init__(self):
            super().__init__("run_recorder")
            default = os.path.join(get_package_share_directory("r2_nav"), "config", "recorder.yaml")
            self.declare_parameter("config", default)
            self.declare_parameter("sim", False)
            cfg = load_config(self.get_parameter("config").value)
            self.reason, self.off_timer = "", None
            self.lock = threading.Lock()

            def launch(cmd):
                if cfg.get("in_process", True):
                    return InProcessBag(cmd)
                log = open(os.path.join(os.path.dirname(cmd[cmd.index("-o") + 1]), "bag.log"), "wb")
                return subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                        start_new_session=True)    # its own group: a Ctrl-C reaches it once, from us

            self.rec = Recorder(cfg, launch, time.time, lambda p: shutil.disk_usage(p).free, self._summarize_later,
                                sim=self.get_parameter("sim").value, repair_later=self._repair_later,
                                reload=lambda: load_config(self.get_parameter("config").value), lidar=self._lidar)
            latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
            self.create_subscription(String, "/r2/mode", self._on_mode, latched)
            self.create_subscription(String, "/r2/auto_mode/reason", self._on_reason, latched)
            self.create_timer(1.0, self._check)      # at rest only this: a dead bag noted (cheap on the Pi 4)
            self.get_logger().info(f"recording every automatic run in {cfg['root']}")
            cut = self.rec.recover()
            if cut:
                self.get_logger().warning(f"runs cut short, summarized now: {', '.join(cut)}")

        def _lidar(self):
            """Where the lidar is on R2 now (sensors.yaml), or None."""
            from r2_nav.shaping import lidar_pose
            from r2_sensors.config import config_path, load_sensors
            try:
                default = os.path.join(get_package_share_directory("r2_sensors"), "config", "sensors.yaml")
                sensors = load_sensors(config_path(default))
                pose = lidar_pose(next(s for s in sensors.values() if s["type"].startswith("rplidar")))
            except Exception as e:           # no lidar or a broken file: the run is recorded all the same
                self.get_logger().warning(f"the lidar's position on R2 is not known: {e}")
                return None
            return dict(zip(("x", "y", "yaw"), pose))

        def _repair_later(self, bag_dir):
            """A bag left without its end (the recorder was killed): rewritten in the background."""
            def work():
                try:
                    os.nice(10)
                except OSError:
                    pass
                try:
                    n = repair_bag(bag_dir)
                    self.get_logger().info(f"bag of {os.path.basename(os.path.dirname(bag_dir))} repaired: {n} messages")
                except Exception as e:           # never takes the node down
                    self.get_logger().error(f"repair of {bag_dir} failed: {e}")
            threading.Thread(target=work, daemon=True).start()

        def _summarize_later(self, run_dir, meta):
            def work():
                try:
                    os.nice(10)                  # this thread only: the navigation comes first
                except OSError:
                    pass
                try:
                    if meta.get("end_reason") == "power off":    # cut short: give the bag its end first
                        try:
                            repair_bag(os.path.join(run_dir, "bag"))
                        except Exception as e:
                            self.get_logger().warning(f"bag of {os.path.basename(run_dir)} not repaired: {e}")
                    write_summary(run_dir, meta, read_bag)
                    with self.lock:
                        gone = self.rec.trim()
                    if gone:
                        self.get_logger().info(f"old runs removed: {', '.join(gone)}")
                except Exception as e:           # never takes the node down
                    self.get_logger().error(f"summary of {os.path.basename(run_dir)} failed: {e}")
            threading.Thread(target=work, daemon=True).start()

        def _on_reason(self, msg):
            self.reason = msg.data

        def _cancel_off(self):
            if self.off_timer is not None:
                self.off_timer.cancel()
                self.destroy_timer(self.off_timer)
                self.off_timer = None

        def _on_mode(self, msg):
            with self.lock:
                if msg.data:
                    self._cancel_off()
                    self.rec.on_mode(msg.data, "")
                elif self.rec.tracker.current and self.off_timer is None:
                    # once, half a second later: the reason comes just after "" and goes in the bag too
                    self.off_timer = self.create_timer(OFF_DELAY_S, self._off_due)

        def _off_due(self):
            with self.lock:
                self._cancel_off()
                self.rec.on_mode("", self.reason)

        def _check(self):
            with self.lock:
                err = self.rec.cur and self.rec.cur["meta"].get("recorder_error")
                self.rec.check()
                new = self.rec.cur and self.rec.cur["meta"].get("recorder_error")
                if new and new != err:
                    self.get_logger().error(new)

        def close(self):
            with self.lock:
                self.rec.on_mode("", "shutdown")

    rclpy.init(args=args)
    node = RunRecorderNode()
    try:
        spin(node)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        node.close()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
