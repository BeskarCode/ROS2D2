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


# map_nav plans in a process of its own, never on the navigator's single-threaded executor
from pathlib import Path  # noqa: E402

from r2_nav.nav_node import NODE_NAMES  # noqa: E402


def test_map_nav_is_a_process_of_its_own():
    assert "map_nav" not in NODE_NAMES
    with pytest.raises(SystemExit):
        pick(["navigator", "map_nav"])
    src = (Path(__file__).parents[1] / "launch" / "nav.launch.py").read_text(encoding="utf-8")
    assert 'arguments=["navigator", "follow", "wander"]' in src
    assert 'node("map_nav"' in (Path(__file__).parents[1] / "r2_nav" / "map_launch.py").read_text(encoding="utf-8")
