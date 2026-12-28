# Looking at a run in Lichtblick

Every automatic run R2 makes is recorded (Setup → Runs). [Lichtblick](https://github.com/lichtblick-suite/lichtblick)
(free, open source, no account) opens those recordings and shows them on a timeline: what the lidar
saw, the speed asked against the speed R2 really made, the distance sensors and why the navigator
decided each thing. It is the tool for tuning the navigation with real data.
[Español](README_es.md).

![A run in Lichtblick: R2 and the lidar in 3D, speed and turn asked against measured, the Pico sensors and the navigator's reason](../../media/lichtblick-run.gif)

## Set it up (once)

1. Install Lichtblick from its [releases](https://github.com/lichtblick-suite/lichtblick/releases)
   (Windows, macOS, Linux).
2. Copy this folder (`tools/lichtblick`) to your computer. If it is not at
   `C:\Claude\R2D2\ROS2D2\tools\lichtblick`, change the two paths that point to it: the mesh in
   `r2d2.urdf` and the `url` of the R2 layer in `runs_layout.json` (Lichtblick needs absolute paths).
3. In Lichtblick: left bar → **Layouts** → **Import from file…** → `runs_layout.json`. It is kept
   for next time as "R2 runs".

## Open a run

1. In the web console, **Setup → Runs**, open a run and press **Download bag**: a `.mcap` file.
2. In Lichtblick, **Open local file(s)…** (or drag the file onto the window) and choose "R2 runs"
   in Layouts.
3. Move along the timeline at the bottom, or press play. Every panel follows the same time.

A run starts when a mode switches on and ends when it switches off. A run recorded in the
simulation (`sim:=true`) has no IMU, so the IMU line stays empty there.

## R2 live

Lichtblick can also show R2 while it drives, with the same layout. The easy way is the console's **Open in
Lichtblick** button, in Live (see the [manual](../../MANUAL.md#live)). Without the console, with these scripts:
your computer must be on R2's WiFi (or on its cable), with ssh access to the Pi.

- **Windows**: `powershell -ExecutionPolicy Bypass -File live.ps1 -Login pi@10.42.0.1` (add
  `-Key C:\path\to\key` if you log in with a key). Lichtblick opens by itself, already connected.
  If the Pi's address changes (your home cable), `-HostKeyAlias 10.42.0.1` uses R2's host key you
  already have.
- **Linux, macOS**: `./live.sh pi@10.42.0.1`, and in Lichtblick **Open connection** →
  **Foxglove WebSocket** → `ws://localhost:8765`.

Choose the "R2 runs" layout. Close the window (or Ctrl+C) to end.

It only looks: the connection takes no commands, so nobody can drive R2 from Lichtblick. It goes through
an ssh tunnel (nothing is opened on R2's network), installs nothing, and the Pi only works for it while you
are connected. The emergency stop is still where it was: the controller and the console.

## What each panel shows

| Panel | What it shows |
|---|---|
| **3D** | R2 (the console's detailed model, at real size) where the odometry puts it, the lidar points around it and where each distance sensor sits. The yellow line goes to the odometry's origin (where it started counting). |
| **Speed: asked and measured** | `asked` is what the navigator asked the feet for (`/foot/cmd_vel`, m/s); `measured` is what R2 really did, from the odometry (lidar + IMU, R2 has no wheel encoders). |
| **Turn: asked and measured** | The same for turning (rad/s), plus the IMU's own reading on the real droid. |
| **Pico sensors** | The distance each ultrasonic and ToF sensor gave (m). |
| **Why (navigator)** | The navigator's state at that moment: `why` in words, the speed and turn it chose, and under `stops` how far each sensor would let it go. |

## How it helps tune the navigation

The settings are in Setup → Navigation (`nav.yaml`). Look for these patterns:

- **Measured speed far behind asked, for a long time.** R2 is slower to get going than the navigator
  thinks: lower `accel`, or raise `max_drive_power` if R2 never reaches `max_speed`.
- **Measured speed above asked, or going up and down.** R2 overshoots: lower `max_speed` or `accel`.
  A slope or a heavy carpet shows up here too.
- **Turn measured late or short of asked.** Lower `turn_accel_deg` or `max_turn_deg`; if R2 never
  turns as fast as asked, raise `max_turn_power`.
- **R2 stopped and you do not know why.** Go to the moment it stopped: `why` says it in words, and
  `stops` says which sensor was the closest. The 3D shows whether the lidar agreed.
- **A sensor that jumps** (a sudden drop to a short distance and back, like a sonar echo on a
  shiny floor). It can stop R2 for nothing: check that `filter` is on, give the sensors more time
  with `reaction_s`, or move or aim the sensor (Setup → Sensors shows where it is).
- **R2 stops too far or too close to things.** Compare the lidar points in 3D with `safety_radius`
  (the circle R2 keeps clear), `slow_from` (where it starts slowing down) and `half_width` (the
  corridor it needs).
- **It waited, backed up or searched when it should not have.** The `why` text names the move; the
  times for each are `sudden_wait_s`, `recover_wait_s`, `forward_stuck_s` and `wait_max_s`.

Change one setting at a time, make the same run again and compare the two recordings.

## The files

- `runs_layout.json`: the layout (panels and topics).
- `r2d2.urdf`: R2 for the 3D panel: the detailed model on `base_link`, 1.09 m tall.
- `r2d2-vladimirov.dae` and `.png`: the model and its colours (credits in [CREDITS.md](CREDITS.md)).
- `live.ps1`, `live.sh`, `live_bridge.sh`: the live connection.
