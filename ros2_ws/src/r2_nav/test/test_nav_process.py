# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""NAV-11: the nav executable runs the nodes it is given, by name."""
import pytest

from r2_nav.nav_node import pick


def test_nav_executable_takes_node_names():
    assert pick(["wander", "navigator", "follow"]) == ["navigator", "follow", "wander"]
    with pytest.raises(SystemExit):
        pick([])
    with pytest.raises(SystemExit):
        pick(["navigator", "dead_reckoning"])      # dead_reckoning stays a process of its own
