# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""repair_bag on the Pi: a bag whose writer died without closing it (as run_recorder killed with
SIGKILL, Pi 5 2026-12-24) is rewritten with its footer, keeping the chunks that reached the card."""
import subprocess
import sys
import textwrap

import pytest

pytest.importorskip("rosbag2_py")

WRITE_AND_DIE = textwrap.dedent("""
    import os, sys, rosbag2_py
    from rclpy.serialization import serialize_message
    from std_msgs.msg import String
    w = rosbag2_py.SequentialWriter()
    w.open(rosbag2_py.StorageOptions(uri=sys.argv[1], storage_id="mcap"),
           rosbag2_py.ConverterOptions(input_serialization_format="cdr", output_serialization_format="cdr"))
    w.create_topic(rosbag2_py.TopicMetadata(id=0, name="/nav/state", type="std_msgs/msg/String", serialization_format="cdr"))
    for i in range(3000):                    # ~3 MB: a few chunks reach the file
        w.write("/nav/state", serialize_message(String(data=f"{i:06d}" + "x" * 1000)), i * 1000)
    os._exit(0)                              # no close: no summary, no footer
""")


def test_a_bag_cut_by_a_kill_is_rewritten_with_its_end(tmp_path):
    from r2_nav.bag_reader import read_bag, repair_bag
    from r2_nav.run_recorder_node import mcap_complete
    bag = tmp_path / "bag"
    subprocess.run([sys.executable, "-c", WRITE_AND_DIE, str(bag)], check=True)
    cut = next(bag.glob("*.mcap"))
    assert cut.stat().st_size > 0 and not mcap_complete(str(cut))
    n = repair_bag(str(bag))
    mcaps = list(bag.glob("*.mcap"))
    assert len(mcaps) == 1 and mcap_complete(str(mcaps[0]))
    assert n > 1000
    assert sum(1 for _ in read_bag(str(bag))) == n
