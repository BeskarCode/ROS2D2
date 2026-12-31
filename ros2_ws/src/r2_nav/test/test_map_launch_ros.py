# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The map's nodes change with the launch running: the old ones end (also with respawn), then the new ones
start, and what is not the map's stays. With `sleep` in place of the nodes. Needs ROS (the Pi, Docker)."""
import asyncio
import os

import pytest

pytest.importorskip("launch")
pytest.importorskip("launch_ros")

from launch import LaunchDescription, LaunchService  # noqa: E402
from launch.actions import DeclareLaunchArgument, ExecuteProcess  # noqa: E402

from r2_nav import map_choice  # noqa: E402
from r2_nav.map_launch import map_switch  # noqa: E402


def alive(p):
    pid = p.process_details["pid"] if p.process_details else 0
    try:
        os.kill(pid, 0)
        return pid > 0
    except OSError:
        return False


def test_the_map_changes_and_the_rest_stays(tmp_path):
    path, made, overlap = str(tmp_path / "map.json"), [], []
    other = ExecuteProcess(cmd=["sleep", "60"])

    def actions(slam, name):
        overlap.extend(p for _, group in made for p in group if alive(p))
        if name == "roto":
            raise ValueError("no such map")
        group = [] if slam == "off" else [ExecuteProcess(cmd=["sleep", "60"], respawn=True, respawn_delay=0.2) for _ in range(2)]
        made.append(((slam, name), group))
        return group

    async def go():
        ls = LaunchService()
        ls.include_launch_description(LaunchDescription([DeclareLaunchArgument("slam", default_value="localize"),
                                                         DeclareLaunchArgument("map", default_value="casa"),
                                                         other, *map_switch(actions, path, look_s=0.1)]))
        task = asyncio.ensure_future(ls.run_async())
        try:
            await asyncio.sleep(1)
            first, pid = made[0][1], other.process_details["pid"]
            assert all(alive(p) for p in first)
            map_choice.choose("mapping", "", path)
            await asyncio.sleep(1.5)
            assert not any(alive(p) for p in first) and all(alive(p) for p in made[1][1])
            map_choice.choose("localize", "roto", path)          # it cannot start: no map, and ROS2D2 goes on
            await asyncio.sleep(1.5)
            assert not any(alive(p) for p in made[1][1])
            map_choice.choose("off", "", path)
            await asyncio.sleep(1)
            map_choice.choose("localize", "garaje", path)
            await asyncio.sleep(1)
            assert [c for c, _ in made] == [("localize", "casa"), ("mapping", ""), ("off", ""), ("localize", "garaje")]
            assert all(alive(p) for p in made[3][1]) and overlap == []
            assert alive(other) and other.process_details["pid"] == pid
        finally:
            await ls.shutdown()
            assert await asyncio.wait_for(task, 20) == 0
        assert not alive(other) and not any(alive(p) for p in made[3][1])

    asyncio.run(go())
