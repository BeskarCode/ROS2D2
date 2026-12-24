# r2_imu_bno085_cpp

*En español: [README_es.md](README_es.md)*

The BNO085 IMU node of [`r2_imu_bno085`](../r2_imu_bno085), written again in C++. It does **the same**:
the same topics (`/imu/data`, `/imu/tilt`, `/imu/impact`, `/imu/status`), services (`/imu/level_here`,
`/imu/heading_zero`, `/imu/forget_calibration`), parameters, `/tf_static` and settings file
(`~/.config/ros2d2/imu.yaml`), so the console and the rest of ROS2D2 do not see which one runs. What
changes is the cost on the Pi 4: **2.2 % of a core instead of 10.1 %**, and 61 MB instead of 112 MB
(measured with the real board, see [PERF.md](../../../PERF.md)).

It is the default. To run the Python one instead:

```
ros2 launch r2_bringup dome_tracker.launch.py imu_impl:=python   # the whole droid
ros2 launch r2_imu_bno085 imu.launch.py imu_impl:=python         # the IMU alone
```

On the droid, put `imu_impl:=python` in `R2D2_ARGS` (`/etc/default/r2d2`). Both use the
`config/imu.yaml` of `r2_imu_bno085`, and wiring, setup and console are as in
[its README](../r2_imu_bno085/README.md).

Why it is cheaper: the Python node woke up every 10 ms to look at the serial port; here a thread
waits in `poll()` and the port wakes it once per frame (19 bytes). The parsing, the maths and the
settings are plain C++ with no ROS (`imu_core`), and the node only publishes.

## The same results as the Python node

The Python package is the referee. `test/make_fixtures.py` runs its code (frame parser, mounting
and levelling, settings file, status JSON, simulation) on hundreds of cases and writes what it got
to `test/fixtures/*.txt`; the C++ tests (gtest) read those files and must give the same numbers
(to 1e-9) and the same texts, byte for byte: the status JSON as `json.dumps`, `imu.yaml` as
`yaml.safe_dump`, roundings as Python's `round`. The node test (`test/test_node_ros.py`) checks
both nodes from outside, the same way.

```
cd ros2_ws/src/r2_imu_bno085 && python -m pytest test             # includes: the fixtures are current
python ros2_ws/src/r2_imu_bno085_cpp/test/make_fixtures.py         # write them again after changing the Python code
colcon test --packages-select r2_imu_bno085_cpp                    # on a Pi: the gtests
python3 -m pytest -q ros2_ws/src/r2_imu_bno085_cpp/test/test_node_ros.py                          # the C++ node
IMU_PKG=r2_imu_bno085 python3 -m pytest -q ros2_ws/src/r2_imu_bno085_cpp/test/test_node_ros.py    # the Python one
```

A change to the IMU's behaviour goes into the Python node first, then the fixtures, then here.

Builds on Jazzy (Pi 5) and Lyrical (Pi 4); 1 min 54 s on the Pi 4.
