# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
from r2_sensors.latest import Latest


def make():
    calls = []

    def deserialize(data, msg_type):
        calls.append(data)
        return f"{msg_type}:{data}"
    return Latest("T", deserialize), calls


def test_only_the_newest_is_deserialized_and_only_once():
    lt, calls = make()
    for i in range(5):
        lt.put(float(i), f"b{i}")
    assert lt.take() == (4.0, "T:b4")
    assert lt.take() is None                  # nothing new since
    assert lt.peek() == (4.0, "T:b4")         # still there to look at
    assert calls == ["b4"]


def test_before_anything():
    lt, calls = make()
    assert lt.take() is None and lt.peek() is None and lt.at is None and calls == []


def test_forget():
    lt, _ = make()
    lt.put(1.0, "x")
    lt.forget()
    assert lt.peek() is None and lt.at is None
