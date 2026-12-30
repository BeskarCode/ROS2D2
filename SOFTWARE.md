# ROS2D2 software

How the software fits together: the ROS 2 nodes, the topics between them, and how an order ends up
on the Arduino Mega's serial port. Taken from the live graph of the Raspberry Pi 4 in the droid
(December 2026). The hardware it runs on: [HARDWARE.md](HARDWARE.md).

![How the ROS2D2 software fits together](media/software.png)

## Three columns: sense, decide, act

- **Sensors** (left) are drivers that only publish: the RPLIDAR C1 (`/scan`), the odometry from the
  lidar and the IMU (`/odom`; R2 has no wheel encoders), the BNO085 IMU (`/imu/data`,
  `/imu/impact`), the Pico 2 with the ultrasonic and ToF sensors (`/range/*`), the camera with
  its face and hand detector (`/cameras/cam1/faces`, `/cameras/cam1/hands`) and the colour finder
  (`/marker`).
- **Modes** (middle) decide what to do: `navigator` (go to a point, go forward, patrol), `wander`
  (free roam), `follow` (follow a colour, come here, gestures) and `dome_tracker` (the dome looks
  at a face); with the map on, `explore` gives `navigator` the next edge of the map to go to. They publish what they want: `/foot/cmd_vel` for the feet, `/dome/speed_cmd` for
  the dome, `/pad/foot` and `/pad/dome` for the virtual remote, `/mega/command` for sounds and
  MarcDuino functions.
- **`mega_bridge`** (right) is the only node that talks to the Mega. It turns those topics into
  text lines on the USB serial port (115200 baud, one order per line) and publishes what the Mega
  answers (`/r2/mode`, `/r2/auto_mode`, `/r2/track_mode`, `/mega/pads`).

## The serial protocol with the Mega

| Pi → Mega | What it does |
|---|---|
| `ROS:FOOT:<drive>,<turn>` | the feet, Sabertooth units −127..127; only with the autonomous mode on |
| `ROS:DOME:<speed>` | the dome, −127..127; only with face tracking or a mode on |
| `ROS:PAD:F\|D,…` | the virtual remote's pads (sticks limited to 20 %) |
| `ROS:AUTO:0`, `ROS:TRACK:0` | switch the autonomous mode or face tracking off (only the controller switches them on) |
| `ROS:BIND:<COMBO>,<mode>` | bind a controller combo to a mode |
| `MD:<n>`, `S1:<cmd>`, `S3:<cmd>` | a MarcDuino function, or a raw command to the dome or body MarcDuino |

| Mega → Pi | Meaning |
|---|---|
| `AUTO ON <mode>`, `AUTO OFF <reason>` | the autonomous mode changed (reason: boot, button, stick, controller, pi) |
| `TRACK ON`, `TRACK OFF <reason>` | face tracking changed |
| `OK …`, `ERR …` | answers to commands |

The Mega stops the feet and the dome if no order arrives for 300 ms, and the PS3 controller, by
Bluetooth straight to the Mega, always wins.

## The web console

The browser never speaks DDS. Pages come from `web_console` (`http://<pi>:8080`), which also has a
small HTTP API (settings, system, Pico, lidar) and a WebSocket relay to the bridge. The bridge is
`foxglove_bridge` (C++) by default, or rosbridge with `web_bridge:=rosbridge`; it only listens
inside the Pi (`127.0.0.1:9090`) and only passes the topics and services on a closed list. The
relay also cuts a page that tries to publish a topic outside that list. Camera video comes from
`web_video_server` as MJPEG. Details: [ros2_ws/src/r2_web](ros2_ws/src/r2_web).

## Safety, at every layer

- The modes only drive where a sensor looks, and an obstacle overrides everything else.
- `mega_bridge` sends the feet only while the autonomous mode is on.
- The Mega stops after 300 ms without orders.
- An impact on the IMU switches the autonomous mode off.
- Only the controller can switch the autonomous mode on.

## How it is spread

- **One service:** systemd's `r2d2.service` runs
  `ros2 launch r2_bringup dome_tracker.launch.py $R2D2_ARGS`, with the options in
  `/etc/default/r2d2` (`sim:=true`, `web_bridge:=…`, `imu_impl:=…`). The lidar driver has its own
  `r2d2-lidar.service`, started when the lidar is plugged in.
- **DDS stays inside the Pi:** Cyclone DDS, `ROS_DOMAIN_ID=2`,
  `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`. No topic goes out to the WiFi; from outside there is
  only HTTP and the console's WebSocket.
- **One Pi at a time:** the Pi 4 in the droid runs ROS 2 Lyrical (about 20 nodes, ~19 % CPU with the
  console closed). An optional Pi 5 runs the same code on ROS 2 Jazzy, with optional Nav2 and
  slam_toolbox. Never both in the droid at once.
- **Simulation:** with `sim:=true`, `sim_world` (r2_sim) replaces the sensor column and publishes
  the same topics from a simulated room, so the modes and the console run unchanged.
- **Each run is recorded:** `run_recorder` writes an MCAP bag per run (from a mode switching on
  until it switches off), listed in Setup → Runs.

The packages are listed in the [README](README.md#packages-ros2_wssrc).
