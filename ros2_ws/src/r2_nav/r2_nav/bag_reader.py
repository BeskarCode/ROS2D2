# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""A run's bag read on the Pi with rosbag2_py: (topic, time s, plain dict) for run_summary.summarize.
The time is when the recorder received the message (its log time), the same clock for every topic."""
from rclpy.serialization import deserialize_message
from rosidl_runtime_py.utilities import get_message

from r2_nav.run_summary import msg_to_dict


def read_bag(path):
    """A bag with no metadata.yaml (cut short by a power off) is reindexed first: what reached the
    card, up to the last chunk written, can then be read."""
    import os

    import rosbag2_py
    options = rosbag2_py.StorageOptions(uri=path, storage_id="mcap")
    if not os.path.exists(os.path.join(path, "metadata.yaml")):
        rosbag2_py.Reindexer().reindex(options)      # fails (and so does the run's read) on an empty file
    reader = rosbag2_py.SequentialReader()
    reader.open(options,
                rosbag2_py.ConverterOptions(input_serialization_format="cdr", output_serialization_format="cdr"))
    types = {t.name: get_message(t.type) for t in reader.get_all_topics_and_types()}
    while reader.has_next():
        topic, data, stamp_ns = reader.read_next()
        try:
            msg = deserialize_message(data, types[topic])
        except Exception:            # a message this build cannot read: skipped, not the whole run
            continue
        yield topic, stamp_ns / 1e9, msg_to_dict(msg)
