# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import pytest
rclpy = pytest.importorskip("rclpy")
pytest.importorskip("vision_msgs")

def test_face_detector_spins_with_run(monkeypatch):
    import r2_nav.spin
    from r2_vision import face_detector_node as m
    seen = []
    monkeypatch.setattr(r2_nav.spin, "run", lambda *cls, **kw: seen.append(cls))
    def boom(*a, **kw):
        raise AssertionError("rclpy.spin used")
    class FakeNode:                                   # no real node, no ROS context: the test only looks at main()
        def destroy_node(self):
            pass
    monkeypatch.setattr(rclpy, "spin", boom)
    monkeypatch.setattr(rclpy, "init", lambda *a, **kw: None)
    monkeypatch.setattr(rclpy, "try_shutdown", lambda *a, **kw: None)
    monkeypatch.setattr(m, "FaceDetectorNode", FakeNode)
    m.main()
    assert seen == [(FakeNode,)]
