# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""When camera_node sends camera_info. It only carries the picture's size, which the dome tracker,
the follow and wander nodes and the web console read for the width: with every picture (15-30 a
second, to each of them) was wasted work; at once when the size changes, else once a second."""

INFO_EVERY = 1.0      # s between camera_info messages while the size stays the same


def info_due(size, last_size, now, last_at, every=INFO_EVERY):
    """Is a camera_info due? The first one, a new size, or `every` seconds after the last."""
    return last_at is None or size != last_size or now - last_at >= every
