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
