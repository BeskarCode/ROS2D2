# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""bag_reader on the Pi (rosbag2_py): a bag cut short by a power off has no metadata.yaml; it is
reindexed and read up to where it was written."""
import os

import pytest

rosbag2_py = pytest.importorskip("rosbag2_py")
from rclpy.serialization import serialize_message  # noqa: E402
from std_msgs.msg import String  # noqa: E402

from r2_nav.bag_reader import read_bag  # noqa: E402


def test_a_bag_without_metadata_is_reindexed_and_read(tmp_path):
    uri = str(tmp_path / "bag")
    w = rosbag2_py.SequentialWriter()
    w.open(rosbag2_py.StorageOptions(uri=uri, storage_id="mcap"),
           rosbag2_py.ConverterOptions(input_serialization_format="cdr", output_serialization_format="cdr"))
    try:
        topic = rosbag2_py.TopicMetadata(id=0, name="/r2/mode", type="std_msgs/msg/String", serialization_format="cdr")
    except TypeError:                                         # an older rosbag2_py, no id
        topic = rosbag2_py.TopicMetadata(name="/r2/mode", type="std_msgs/msg/String", serialization_format="cdr")
    w.create_topic(topic)
    for i in range(5):
        w.write("/r2/mode", serialize_message(String(data=f"m{i}")), (1_000 + i) * 1_000_000_000)
    del w
    os.remove(os.path.join(uri, "metadata.yaml"))           # as a power off leaves it
    msgs = list(read_bag(uri))
    assert [m[2]["data"] for m in msgs] == ["m0", "m1", "m2", "m3", "m4"]
