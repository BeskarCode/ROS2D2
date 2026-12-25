# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""R2's real shape in the simulator: three feet and the skirt, about the middle of the outer feet's axle."""
import math

import pytest

from r2_sim.body import Body
from r2_sim.world import World, blocked_move, move

DIMS = dict(front_tip=0.50, front_width=0.20, front_back=0.22, side_front=0.20, side_back=0.22, width=0.74, gap=0.38,
            skirt_front=0.39, skirt_back=-0.07, skirt_width=0.46, skirt_z=0.20)


def _world(**box):
    w = World.empty()
    w.body = Body(**DIMS)
    if box:
        assert w.apply(dict({"op": "add", "kind": "box", "w": 0.1, "h": 0.1}, **box)) is None
    return w


def test_the_front_foot_touches_what_the_circle_misses():
    w = _world(x=0.50, y=0.0)                              # its near face at 0.45 m, the foot's tip at 0.50 m
    assert blocked_move(w, (0.0, 0.0, 0.0))
    w.body = None                                          # the 0.30 m circle
    assert not blocked_move(w, (0.0, 0.0, 0.0))


def test_turning_on_the_spot_sweeps_the_front_foot_into_a_box():
    w = _world(x=0.0, y=0.50)                              # beside it: free until the front foot comes round
    assert not blocked_move(w, (0.0, 0.0, 0.0))
    bumps = []
    for _ in range(40):
        w.pose, bump = move(w, 0.0, 0.5, 0.1)
        bumps.append(bump)
    assert not bumps[0] and bumps[-1]
    assert 0.8 < w.pose[2] < math.pi / 2                   # it stayed where the foot met the box


def test_between_the_feet_is_free_and_behind_a_foot_is_not():
    post = {"kind": "post", "r": 0.02, "h": 0, "w": 0}
    assert not blocked_move(_world(x=-0.15, y=0.0, **post), (0.0, 0.0, 0.0))
    assert blocked_move(_world(x=-0.15, y=0.28, **post), (0.0, 0.0, 0.0))
    assert not blocked_move(_world(x=-0.26, y=0.28, **post), (0.0, 0.0, 0.0))


def test_a_low_box_goes_under_the_skirt_and_a_tall_one_does_not():
    spot = {"x": 0.10, "y": 0.0, "w": 0.1, "h": 0.1}
    assert not blocked_move(_world(height=0.10, **spot), (0.0, 0.0, 0.0))
    assert blocked_move(_world(height=0.60, **spot), (0.0, 0.0, 0.0))


def test_something_wholly_inside_a_foot_or_a_foot_inside_it_touches():
    assert blocked_move(_world(x=-0.05, y=0.28, w=0.02, h=0.02), (0.0, 0.0, 0.0))
    assert blocked_move(_world(x=0.0, y=0.0, w=2.0, h=2.0), (0.0, 0.0, 0.0))


def test_the_wall_and_the_heading():
    w = _world()                                           # the room's wall is at x = 3
    assert not blocked_move(w, (2.45, 0.0, 0.0))
    assert blocked_move(w, (2.55, 0.0, 0.0))               # the tip is through it
    assert not blocked_move(w, (2.55, 0.0, math.pi))       # facing away: its back is at 0.22 m


def test_sweep_is_the_farthest_corner():
    b = Body(**DIMS)
    assert b.sweep == pytest.approx(math.hypot(0.50, 0.072), abs=1e-3)
    assert Body(**dict(DIMS, front_tip=0.35)).sweep == pytest.approx(math.hypot(0.22, 0.37), abs=1e-3)


def test_move_with_the_circle_is_as_before():
    w = World.empty()
    w.pose = [2.69, 0.0, 0.0]
    pose, bump = move(w, 0.3, 0.2, 0.1)
    assert bump and pose == [2.69, 0.0, pytest.approx(0.02)]     # held by the wall, still turns
    pose, bump = move(w, 0.0, 0.2, 0.1)
    assert not bump


def test_a_new_room_keeps_the_body():
    w = _world()
    b = w.body
    w.apply({"op": "room", "name": "living"})
    assert w.body is b


def test_the_leg_caps_hit_tall_things_and_pass_over_low_ones():
    kw = dict(front_tip=.53, front_width=.18, front_back=.17, side_front=.18, side_back=.18, width=.72, gap=.36,
              skirt_front=.58, skirt_back=.18, skirt_width=.50, skirt_z=.20)
    caps = Body(**kw, caps=dict(half_width=.38, front=.21, back=.11, z=.45))
    assert caps.sweep == Body(**kw).sweep                     # they are inside what the body sweeps
    for height, hit in ((1.0, True), (0.3, False)):
        w = World(pose=(0.0, 0.0, 0.0), room=(-4, 4, -4, 4))
        w.apply(dict(op="add", kind="box", x=.16, y=.42, w=.1, h=.1, height=height))     # its near face at 37 cm
        assert caps.touches(w, w.pose) is hit
        assert Body(**kw).touches(w, w.pose) is False
