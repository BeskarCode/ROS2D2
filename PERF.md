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

The Pi 5 rows have no sensors plugged in (no IMU, Pico, camera, lidar nor Mega): they are not comparable with the Pi 4's. States B and C are still to measure (they need the camera and the controller).

The S3 row has the console open in a browser (rosbridge 17 %): not comparable with the A rows above, which had no console open.
