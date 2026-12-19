# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The lidar's Adjust button: yaw and blind sector from where it sees R2's own body (pure, no ROS)."""

import json
import math
from collections import deque
from pathlib import Path

from r2_sensors.auto_align import MIN_SCANS, answer, propose

STEP = 0.5          # degrees: the C1's 720 rays a turn
RAYS = 720


def _in_arc(deg, lo, hi):
    return (lo <= deg <= hi) if lo <= hi else (deg >= lo or deg <= hi)


def fake(arc_lo, arc_hi, near=0.10, far=3.0, extra=(), n=MIN_SCANS):
    """n scans of 720 rays (-180..180 by 0.5 deg): R2 at `near` inside the arc, a far wall elsewhere;
    extra = (deg, range) for the rays at those degrees."""
    ranges = []
    for i in range(RAYS):
        d = -180.0 + i * STEP
        ranges.append(near if _in_arc(d, arc_lo, arc_hi) else far)
    for deg, r in extra:
        ranges[int(round((deg + 180.0) / STEP)) % RAYS] = r
    return [(math.radians(-180.0), math.radians(STEP), list(ranges)) for _ in range(n)]


def test_this_droid_upside_down():            # 2026-12-19, the scan already mirrored by the driver
    p = propose(fake(12, 162), inverted=True)
    assert p["ok"] and p["yaw_deg"] == 93 and p["fov_deg"] == 360
    assert p["blind_sectors"] == [[-167, -7]] and p["arc"] == [12, 162]


def test_this_droid_upright():
    p = propose(fake(-162, -12), inverted=False)
    assert p["ok"] and p["yaw_deg"] == -93 and p["blind_sectors"] == [[-167, -7]]


def test_arc_across_180_is_one_arc():
    p = propose(fake(150, -150), inverted=False)
    assert p["ok"] and p["yaw_deg"] == 0 and p["blind_sectors"] == [[145, -145]]


def test_small_gaps_join():                    # a hole in the leg reading
    p = propose(fake(12, 162, extra=[(80, 3.0), (80.5, 3.0), (81, 3.0)]), inverted=True)
    assert p["ok"] and p["arc"] == [12, 162]


def test_something_at_40_cm_rejects_with_where():
    p = propose(fake(12, 162, extra=[(-60, 0.40)]), inverted=True)
    assert not p["ok"] and "40 cm" in p["why"]


def test_no_droid_seen():
    assert not propose(fake(0, 0, near=3.0), inverted=False)["ok"]


def test_too_narrow_or_too_wide():
    assert not propose(fake(0, 40), inverted=False)["ok"]
    assert not propose(fake(-160, 160), inverted=False)["ok"]


def test_needs_half_the_scans():               # droid seen in 9 of 20 only: not the droid
    s = fake(12, 162)
    s[:11] = fake(0, 0, near=3.0)[:11]
    assert not propose(s, inverted=True)["ok"]


def test_too_few_scans():
    p = propose(fake(12, 162)[:5], inverted=True)
    assert not p["ok"] and "not spinning" in p["why"]


def test_answer_without_lidar_in_config():
    ok, msg = answer(deque(fake(12, 162)), None)
    assert not ok and json.loads(msg)["why"].startswith("no lidar")


def test_answer_uses_the_card_inverted():
    ok, msg = answer(deque(fake(12, 162)), {"inverted": True})
    assert ok and json.loads(msg)["yaw_deg"] == 93


def test_scan_crop_serves_auto_align():        # wiring, read as text: rclpy is not on the PC
    src = Path(__file__).parents[1].joinpath("r2_sensors/scan_crop_node.py").read_text(encoding="utf-8")
    assert '"lidar/auto_align"' in src and "deque(maxlen=MIN_SCANS)" in src
