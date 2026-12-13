# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
from r2_camera.pace import FramePacer


def test_jittered_15_fps_feed_keeps_every_frame():          # the 15 Hz floor
    pacer = FramePacer(15)
    times = [i / 15 + (0.012 if i % 2 else -0.012) for i in range(1, 46)]
    assert pacer.due(0.0) and all(pacer.due(t) for t in times)


def test_30_fps_feed_is_halved_and_never_above_fps():
    pacer = FramePacer(15)
    times = [i / 30 + (0.004 if i % 3 == 0 else 0.0) for i in range(90)]
    kept = [t for t in times if pacer.due(t)]
    assert 44 <= len(kept) <= 46
    assert all(sum(1 for k in kept if s <= k < s + 1) <= 16 for s in (0.0, 0.5, 1.0, 1.5))


def test_no_burst_after_a_stall():
    pacer = FramePacer(15)
    pacer.due(0.0)
    after = [1.0 + i / 30 for i in range(6)]                 # 0.2 s at 30 Hz after a 1 s gap
    assert sum(pacer.due(t) for t in after) <= 3


def test_zero_means_no_limit():
    pacer = FramePacer(0)
    assert all(pacer.due(t / 100) for t in range(100))
