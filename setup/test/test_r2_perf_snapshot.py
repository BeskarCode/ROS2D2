# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
# python -m pytest setup/test
import importlib.machinery
import importlib.util
import os

HERE = os.path.dirname(__file__)
_loader = importlib.machinery.SourceFileLoader("r2_perf_snapshot", os.path.join(HERE, "..", "r2-perf-snapshot"))
_spec = importlib.util.spec_from_loader("r2_perf_snapshot", _loader)
p = importlib.util.module_from_spec(_spec)
_loader.exec_module(p)

PIDSTAT = """Linux 6.6.51 (r2)  12/13/26  _aarch64_  (4 CPU)

Average:      UID       PID    %usr %system  %guest   %wait    %CPU   CPU  Command
Average:     1000      1234   12.00    2.40    0.00    0.00   14.40     -  /usr/bin/python3 /home/r2/r2_ws/install/r2_vision/lib/r2_vision/face_detector --ros-args -r __node:=face_detector -r __ns:=/cameras/cam1
Average:     1000      2222    3.00    1.00    0.00    0.00    4.00     -  /opt/ros/jazzy/lib/rf2o_laser_odometry/rf2o_laser_odometry_node --ros-args -r __node:=rf2o

Average:      UID       PID  minflt/s  majflt/s     VSZ     RSS   %MEM  Command
Average:     1000      1234      0.50      0.00  812345  123456   3.10  /usr/bin/python3 /home/r2/r2_ws/install/r2_vision/lib/r2_vision/face_detector --ros-args -r __node:=face_detector -r __ns:=/cameras/cam1
Average:     1000      2222      0.10      0.00  300000   40000   1.00  /opt/ros/jazzy/lib/rf2o_laser_odometry/rf2o_laser_odometry_node --ros-args -r __node:=rf2o
"""

def test_pidstat_rows_joined_by_pid_with_node_names():
    rows = {r["pid"]: r for r in p.parse_pidstat(PIDSTAT)}
    assert rows[1234] == {"pid": 1234, "cpu": 14.4, "rss_kb": 123456, "label": "/cameras/cam1/face_detector"}
    assert rows[2222]["label"] == "/rf2o"

def test_label_without_ros_args_is_the_program():
    assert p.proc_label("/usr/bin/python3 /opt/ros/jazzy/bin/ros2 launch r2_bringup dome_tracker.launch.py") == "ros2"

def test_topic_hz_takes_the_last_average():
    out = "average rate: 29.970\n\tmin: 0.033s max: 0.034s std dev: 0.00031s window: 31\naverage rate: 14.985\n"
    assert p.parse_topic_hz(out) == 14.985
    assert p.parse_topic_hz("WARNING: topic [/scan] does not appear to be published yet\n") is None

def test_only_raw_camera_topics():
    assert p.camera_topics("/cameras/cam1/image_raw\n/cameras/cam1/image_raw/compressed\n/cameras/cam2/image_raw\n/scan\n") == \
        ["/cameras/cam1/image_raw", "/cameras/cam2/image_raw"]

def test_cpu_is_sampled_before_any_hz_subscriber():
    cmds = p.commands(60, ["/cameras/cam1/image_raw", "/scan"])
    assert cmds[0] == ["pidstat", "-u", "-r", "-l", "5", "12"]
    assert cmds[1:] == [["timeout", "12", "ros2", "topic", "hz", "/cameras/cam1/image_raw"],
                        ["timeout", "12", "ros2", "topic", "hz", "/scan"]]

def test_ros_env_matches_the_service_but_keeps_overrides():
    env = p.ros_env({"ROS_DOMAIN_ID": "7"})
    assert env["ROS_DOMAIN_ID"] == "7"
    assert env["RMW_IMPLEMENTATION"] == "rmw_cyclonedds_cpp"
    assert env["ROS_AUTOMATIC_DISCOVERY_RANGE"] == "LOCALHOST"

def test_report_has_total_and_missing_rates():
    hw = {"model": "Raspberry Pi 5 Model B Rev 1.0", "mem_total_kb": 7950000}   # plausible 8 GB MemTotal (04 §7), not read on a board
    md = p.render_report("B", "before", p.parse_pidstat(PIDSTAT), {"/scan": None}, "2026-12-13 10:00", hw)
    assert "| total | 18.4 |" in md and "| /scan | – |" in md
    assert "Raspberry Pi 5 Model B Rev 1.0" in md and "7.6 GB" in md          # 7950000 kB / 1024**2

def test_board_reads_model_and_ram(tmp_path):
    (tmp_path / "model").write_bytes(b"Raspberry Pi 4 Model B Rev 1.4\0")
    (tmp_path / "meminfo").write_text("MemTotal:        3884108 kB\n")
    assert p.board(str(tmp_path / "model"), str(tmp_path / "meminfo")) == \
        {"model": "Raspberry Pi 4 Model B Rev 1.4", "mem_total_kb": 3884108}


def test_rss_missing_from_pidstat_is_read_from_proc(tmp_path):
    # pidstat -r only lists processes that page-faulted in the interval: the rest get VmRSS from /proc
    (tmp_path / "1234").mkdir()
    (tmp_path / "1234" / "status").write_text("Name:\tpython3\nVmRSS:\t   96512 kB\n")
    rows = [{"pid": 1234, "cpu": 1.0, "rss_kb": 0, "label": "x"}, {"pid": 99, "cpu": 1.0, "rss_kb": 0, "label": "gone"}]
    p.fill_rss(rows, str(tmp_path))
    assert rows[0]["rss_kb"] == 96512 and rows[1]["rss_kb"] == 0
