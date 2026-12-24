# ROS2D2 performance log

Measured on the Pi with `setup/r2-perf-snapshot` (CPU per process first, then topic rates). Each
run writes a full report to `~/r2-perf/` on the Pi; copy its totals here, one row per run. %CPU is
pidstat's: 100 = one whole core (a Pi has 4).

States:
- **A** idle: nothing driving, no console page open.
- **B** face tracking on and the console's main page open in a browser.
- **C** the Navigation page open with an automatic mode on (on the droid: Go forward or Free roam).
- **D** Pi 5 only: Nav2 driving with slam_toolbox localization.

| date | commit | board (Pi 4 / Pi 5, RAM) | state | label | %CPU total | top 3 processes | hz image_raw | hz faces | hz /scan |
|---|---|---|---|---|---|---|---|---|---|
| 2026-12-13 | 13edff6 (S1; r2_web only, rest 60a37c5) | Pi 4 Model B Rev 1.1, 3.7 GB, Lyrical | A | base-13edff6 | 50.9 | nav 11.2, /imu 7.1, /pico_bridge 5.1 | – (camera offline) | – | – (lidar not scanning) |
| 2026-12-13 | bc1ca9b | Pi 5 Model B Rev 1.1, 7.8 GB, Jazzy | A | base-bc1ca9b | 9.0 | /web_console 1.8, nav 1.5, /dead_reckoning 1.0 | – (no camera) | – | – (no lidar) |
| 2026-12-13 | f7c5c1e (S2) | Pi 4 Model B Rev 1.1, 3.7 GB, Lyrical | A | s2-f7c5c1e | 49.9 | nav 10.7, /imu 7.2, /dead_reckoning 5.1 | – (camera offline) | – | – (lidar not scanning) |
| 2026-12-13 | f7c5c1e (S2) | Pi 5 Model B Rev 1.1, 7.8 GB, Jazzy | A | s2-f7c5c1e | 9.0 | /web_console 1.8, nav 1.6, /dead_reckoning 1.0 | – (no camera) | – | – (no lidar) |
| 2026-12-13 | 2b6f8fe (S3) | Pi 4 Model B Rev 1.1, 3.7 GB, Lyrical | A + console open | s3-2b6f8fe-console | 76.4 | /rosbridge_websocket 17.3, nav 10.2, /cameras/cam1/camera 9.5 | – (dome cam online, rate not caught) | – | – (lidar not scanning) |
| 2026-12-14 | fc30651 (S8; r2_web fc30651, r2_nav 64c8013) | Pi 4 Model B Rev 1.1, 3.7 GB, Lyrical | A | s8-fc30651 | 51.2 | nav 11.3, /imu 7.2, /pico_bridge 5.3 | 9.1 (dome cam sends 9 fps) | 14.3 | – (lidar not scanning) |

The Pi 5 rows have no sensors plugged in (no IMU, Pico, camera, lidar nor Mega): they are not comparable with the Pi 4's. States B and C are still to measure (they need the camera and the controller).

The S3 row has the console open in a browser (rosbridge 17 %): not comparable with the A rows above, which had no console open.

## Session S9 decisions (2026-12-14)

- **Item 7 (gzip, plan 02 task 13): done.** On the Pi 4, `three.module.min.js` goes from 691 648 B to 170 881 B on the wire; the index page is gzipped too; revalidation answers 304.
- **Item 6 (web server on the EventsExecutor, task 17): discarded.** `/web_console` uses 3.7 % of a core in A, under the 5 % threshold.
- **Item 9 (USB camera JPEG pass-through, task 14): not applicable on the Pi 4.** Its only camera is the network dome cam. Re-evaluate if a USB camera is added.
- **Item 10 (Cyclone DDS 4 MB buffer, task 15): not justified.** `image_raw` arrives at 9.1 Hz, the dome cam's own rate: no frames lost.
- **Item 8 (compressed detector input, task 16): not justified.** `face_detector` uses 2.1 % in A with faces at 14 Hz, far under the 15 % threshold of B. Decided by the user from state A.

## slam_toolbox on the Pi 4 (plan 03 B2, 2026-12-14)

Measured with `docker/slam_perf.sh` on the Pi 4 (Lyrical, slam_toolbox 2.10.0, 3.7 GB) with the live stack
running in domain 2. The bag is from the simulator (3 min of Go-to goals in the `rooms` scene, 15 m driven,
360-ray scans at 10 Hz): the droid had no lidar plugged in. The bag plays in domain 78 with `--clock`;
slam maps it, saves the map, then localizes on it with the bag played again. %CPU is pidstat's (100 = one
core), 24 samples of 5 s. The live stack was in state A (no lidar, autonomous mode off), not C.

| settings (pi4 row + slam_*.yaml) | mapping mean / p95 | localizing mean / p95 | MemAvailable min | swap | map->odom | /nav/state, /odom |
|---|---|---|---|---|---|---|
| 0.05 m, 0.5 s, buffer 10, max range 8, update 5 s (B1) | 6.9 / 13.8 | **28.6** / 46.6 | 1749 MB | 0 | 20 Hz | 10 / 20 Hz |
| fallback: 0.10 m, 1.0 s, buffer 5, max range 6, update 10 s | 7.6 / 12.6 | **26.9** / 47.8 | 1745 MB | 0 | 20 Hz | 10 / 20 Hz |
| fallback, second step: 0.10 m, **2.0 s**, update **20 s** (now the pi4 default) | 6.3 / 11.6 | 15.3 / 34.2 | 1738 MB | 0 | 20 Hz | 10 / 20 Hz |

Budget (Pi 4): mapping ≤ 40 % mean, p95 ≤ 80 %; localizing ≤ 25 %; MemAvailable ≥ 800 MB, no swap. slam_toolbox's
RSS is ~80 MB. `get_throttled` 0x0, 46-48 °C. The pi4 row now has `planner_downsample: 1`, so the planning
grid stays at 0.10 m. Still to do on the droid: 5 + 5 min live with the real lidar (its scans are denser
than the simulator's 360 rays, so the CPU can be higher).

## slam_toolbox on the Pi 5 (plan 03 B2, 2026-12-14)

Same method and the same simulator bag as the Pi 4, on the Pi 5 (Jazzy, slam_toolbox 2.8.5, 7.9 GB, profile
`pi5_8gb`, r2_ws at 5533d55). The live stack was in state A (no lidar, Mega or Pico, autonomous mode off).
Nav2 is not measured yet (plan 03 B12).

| settings (pi5_8gb row) | mapping mean / p95 | localizing mean / p95 | MemAvailable min | swap | map->odom | /nav/state, /odom |
|---|---|---|---|---|---|---|
| 0.05 m, 0.2 s, buffer 10, max range 8, update 5 s (B1) | 2.4 / 4.4 | 7.7 / 14.0 | 6742 MB | 0 | 20 Hz | 10 / 20 Hz |

Budget (Pi 5): mapping ≤ 40 %, localizing ≤ 25 %, MemAvailable ≥ 2 GB: well inside, no fallback needed.
slam_toolbox's RSS is ~42 MB, 47.7 °C. `get_throttled` was 0x50000 (under-voltage and throttling *have
occurred* since boot): the Pi 5's known power supply, not slam. The slam settings are now per profile:
the Pi 4's fallback (max range 6, map update 20 s, mapping buffer 5) lives in its `hardware.py` row, and the
shared `slam_*.yaml` are back to B1's values, which the Pi 5 uses.

## The run recorder (run_recorder, 2026-12-24)

Every automatic run recorded as an MCAP bag (r2_nav `run_recorder`, Setup → Runs). Measured with the
recorder's topics (`config/recorder.yaml`) and a run of 60 s.

| | Pi 5, simulator, Forward | Pi 4, bench (no lidar plugged; IMU, Pico, Mega), R2 parked |
|---|---|---|
| `ros2 bag record` as its own process: first message after the mode on | 0.63 s | 2.34 s (2.2 s of it is the `ros2` command starting) |
| rosbag2_py inside run_recorder (in use): first message | 0.07 s | 0.22 s (by hand, same code) |
| CPU while recording | 4.1 % of a core (the node, bag inside) | 5.0 % (`ros2 bag` process) |
| CPU at rest (no mode) | — | 0.2 % (2.4 % with a 10 Hz timer and the default executor: fixed) |
| Size | 3.1 MB/min | 2.8 MB/min (+ /scan with the lidar) |
| summary.json ready | 2.0 s after the stop | — |

5 GB holds about 27 hours of runs. Still to measure: the Pi 4 with the lidar plugged in, during a real run.

## The IMU node in C++ (r2_imu_bno085_cpp, 2026-12-24)

The same node rewritten in C++ (`imu_impl:=cpp`): the same topics, services, parameters and settings
file, checked against the Python one with fixtures and the same node test. Pi 4 (Lyrical), the real
BNO085 on uart3, the box still, 60 s each, `pidstat` on the node alone (the r2d2 service stopped):

| | Python (`r2_imu_bno085`) | C++ (`r2_imu_bno085_cpp`) |
|---|---|---|
| CPU | 10.1 % of a core | 2.2 % |
| RSS | 112 MB | 61 MB |
| Frames read / bad | 100 a second / 0 | 100 a second / 0 |
| /imu/data | 50 a second | 50 a second |
| Mean tilt (/imu/tilt) | 22.89° | 22.89° |
| Build on the Pi 4 | — | 1 min 54 s |

Where the time went in Python: waking up every 10 ms to look at the port, and the rclpy work for 100
frames a second. The C++ reader waits in `poll()` and the port wakes it once a frame (VMIN 19).

## The console through foxglove_bridge (web_bridge:=foxglove, 2026-12-24)

The pages talk to ROS through foxglove_bridge (C++) instead of rosbridge (Python): the messages leave
the Pi as CDR, as ROS has them, and the page reads them itself (`www/cdr.js`, checked against bytes
and JSON captured from both bridges). Pi 4 (Lyrical, foxglove_bridge 3.6.0), the r2d2 service
running, one console page open in headless Chrome, `pidstat` (% of one core):

| Live, 25 s | rosbridge | foxglove_bridge |
|---|---|---|
| The bridge | 40.3 % | 6.2 % |
| web_console (page server + relay) | 5.0 % | 6.4 % |
| Together | 45.3 % | 12.6 % |

Every screen, 20 s each (foxglove_bridge; rosbridge from the same tour before):

| Screen | rosbridge | foxglove_bridge |
|---|---|---|
| Live, nav.html | 43 % | 6.5-6.7 % |
| Setup → Motion | 32 % | 5.1 % |
| Setup → System, Sensors | 12 % | 1.9-2.2 % |
| Setup → IMU, Runs, Cameras, Modes; phone | 7 % | 1.3-2.0 % |

web_console costs about 1.4 points more: its relay now reads what a page sends, because
foxglove_bridge 3.6.0 does not apply its own list of what a client may publish (a client published
to /zzz/nowhere and /r2/mode in a test); a page that announces a topic outside the list is cut.

50 pages opened and closed in a row: foxglove_bridge kept running (same process, no watchdog
restart). The same bytes come out of foxglove_bridge 3.6.3 and rosbridge 2.7.1 on the Pi 5 (Jazzy).
