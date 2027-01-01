# ROS2D2

> [!IMPORTANT]
> **Featured in the ROS newsletter.** Open Robotics picked ROS2D2 in its weekly
> [ROS News for the week of November 16th, 2026](https://discourse.openrobotics.org/t/ros-news-for-the-week-of-november-16th-2026/60053).
> Thank you! The project's thread on ROS Discourse: <https://discourse.openrobotics.org/t/59920>.

<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/ros2d2-logo-dark.png">
  <img src="media/ros2d2-logo.png" alt="ROS2D2: R2-D2 come to life" width="600">
</picture>
</p>

**Autonomy for an R2-D2 that runs ShadowMD.** A Raspberry Pi with ROS 2 adds the senses (camera,
lidar, distance sensors) and decides where to go; the droid's Arduino Mega keeps driving the
motors, sounds and lights. **The controller always wins.**

<p align="center"><img src="media/r2d2-nandomadrid.jpg" alt="NandoMadrid's R2-D2, the droid ROS2D2 is built for" width="420"></p>

<p align="center"><a href="https://youtu.be/8dV5-jNOtcA"><img src="media/video-r2d2-driving-play.jpg" alt="Video: R2-D2 driving on his own, with the telemetry beside" width="560"></a><br>
<a href="https://youtu.be/8dV5-jNOtcA"><b>▶ Watch the video:</b> R2-D2 driving on his own, lidar only</a></p>

<p align="center"><a href="https://youtu.be/BTg4riwnFX0"><img src="media/video-part-1-play.jpg" alt="Video: add autonomous navigation to your R2-D2, part 1: Raspberry Pi, lidar and IMU" width="560"></a><br>
<a href="https://youtu.be/BTg4riwnFX0"><b>▶ Add it to your droid, part 1:</b> Raspberry Pi, lidar and IMU, in three minutes</a></p>

<p align="center"><a href="https://youtu.be/e5BYuP-flrM"><img src="media/video-calibrate-play.jpg" alt="Video: calibrate your droid: the lidar, the IMU and the drive" width="560"></a><br>
<a href="https://youtu.be/e5BYuP-flrM"><b>▶ Calibrate your droid:</b> the lidar, the IMU and twelve short drives, in two minutes</a></p>

<p align="center"><img src="media/console-navigation-modes.gif" alt="The web console: R2 navigating with the lidar and its sensors"></p>

[The same drive in Lichtblick (video)](https://youtu.be/gD1WBNKOeOY) · [Simulator video](https://youtu.be/Smfn6zQICm0) · [Build thread on astromech.net](https://astromech.net/forums/showthread.php?47099) · [User manual](MANUAL.md) ([castellano](MANUAL_es.md)) · [Hardware](HARDWARE.md) · [The box](hardware/ros2_box_rack_v5) · [Printed parts on Thingiverse](https://www.thingiverse.com/Magodcito/collections/44491354/things)

## What it does

- **The dome follows your face**: a camera and the OpenCV YuNet face detector.
- **Eight automatic modes**, each started from the controller: go forward, patrol, follow a colour,
  free roam (a slow stroll that looks at people with the dome and says hello), come here (stare at
  R2 for a couple of seconds and he turns, centres his dome and comes to stop in front of you),
  gestures (hand signs beside your face, each doing what you give it once: come here, a controller
  combo or a MarcDuino command), explore (he goes towards what he has not seen yet: the edges of his map,
  and then the places he left longest ago; tried in the simulator, not on the
  droid yet), and go to a point (for the simulator: to try the sensors' layout before building it).
- **Sees around itself**: an RPLIDAR C1, VL53L0X and HC-SR04 distance sensors read by a
  Raspberry Pi Pico, and an IMU (Adafruit BNO085).
- **Web console** in any browser: the floor around R2 with the lidar's points, R2 in 3D, cameras,
  sensor setup, Pico firmware updates.
- **Safe by design**: touch the stick and control is back with you at once; the Mega stops the
  dome if the Pi goes quiet for 300 ms.
- **Plugs into your droid with one USB cable**: works with
  [ShadowMD Lite](https://github.com/BeskarCode/ShadowMDLite) (a fork of the original Shadow MD)
  or the classic Shadow MD ([SHADOW_MD_EEBEL](https://github.com/BeskarCode/SHADOW_MD_EEBEL));
  in both it is enabled with `ENABLE_ROS2D2`, off by default.
- **Printable hardware**: a rack box for the Pi, the Pico board and the 24 → 5 V converter, and
  tilting sensor mounts.
- **Try it without a droid**: a simulator with rooms, and a Docker test bench on a PC.

> **You can start trying it on your own droid.** ROS2D2 has been running inside the author's R2-D2
> since December 2026, next to ShadowMD Lite and joined to the Mega by one USB cable. The web console,
> the lidar and the IMU are ready to use, and *Go forward* already drives the real droid. The other
> automatic modes have only run in the simulator so far: they come next.
>
> We improve it every day, so expect changes, and try it in a clear place with the controller in your hand.
> Come along on the journey: the more droids that join, the more things will come out of it. Tell us how
> it goes, or ask anything, in the [build thread](https://astromech.net/forums/showthread.php?47099) or in
> an issue.

<p align="center"><img src="media/usb-link.png" alt="ROS2D2 joins your droid through a single USB cable"></p>

## How it works

A Raspberry Pi 4 sits on top of the droid's Arduino Mega and talks to it over USB serial. The first
demo, the dome turning to look at you, is the [DomeTracker](https://github.com/BeskarCode/DomeTracker)
proof of concept split into ROS 2 nodes:

```
 camera ──image_raw──> face detector ──faces──> dome tracker ──/dome/speed_cmd──> Mega bridge ──DM:<speed>──> Mega
```

How the whole thing fits together today, every node and the topics between them down to the
Mega's serial port: [SOFTWARE.md](SOFTWARE.md). Which ROS packages we use as they are, which we
modified and which are ours: [ROS_PACKAGES.md](ROS_PACKAGES.md) ([en castellano](ROS_PACKAGES_es.md)).

<p align="center"><a href="SOFTWARE.md"><img src="media/software.png" alt="How the ROS2D2 software fits together"></a></p>

## The web console

ROS2D2 has its own web console, served by the Pi (`http://<pi>:8080`), to watch and set up the droid
from any browser.
Everything it does, page by page: the **[user manual](MANUAL.md)** ([en castellano](MANUAL_es.md)); its
**Manual** button opens it at the page you are on.

**Live**: the floor around R2 seen from above with the lidar's points, the free circle and each
sensor's beam, R2 in 3D, what it is doing and why, the cameras and the warnings.

<p align="center"><img src="media/console-navigation-modes.gif" alt="Live: what R2 sees in 2D, in 3D and both at once"></p>

**Setup → Sensors**: where each sensor sits and what it covers. Drag a test object round R2 and the
sensors that would see it light up; switch a sensor that gives false readings to *ignored* in one
click; set the lidar (motor, scan mode, blind sectors) and read what it says about itself.

<p align="center"><img src="media/console-sensors-setup.gif" alt="Setup, Sensors: each sensor picked shows its beam and its settings, with the coverage below"></p>

**Setup → Modes**: each automatic mode starts with its own controller combination. What each one does
(*Go to a point* is for the simulator only: without wheel encoders its position drifts on the droid):

<div align="center">

| | |
|---|---|
| ![Go to a point](ros2_ws/src/r2_web/www/img/modes/goto.svg) | ![Go forward](ros2_ws/src/r2_web/www/img/modes/forward.svg) |
| ![Patrol](ros2_ws/src/r2_web/www/img/modes/patrol.svg) | ![Follow a colour](ros2_ws/src/r2_web/www/img/modes/follow.svg) |
| ![Free roam](ros2_ws/src/r2_web/www/img/modes/free.svg) | ![Come here](ros2_ws/src/r2_web/www/img/modes/come.svg) |
| ![Gestures](ros2_ws/src/r2_web/www/img/modes/gestures.svg) | ![Explore](ros2_ws/src/r2_web/www/img/modes/explore.svg) |

</div>

**Setup → Runs**: every automatic run is recorded. The console itself shows it: the speed and turn asked against
what R2 really did, the map he saw with his path, and why the navigator decided each thing.

<p align="center"><a href="MANUAL.md#setup--runs"><img src="media/manual/runs.png" alt="Setup, Runs: a real Go forward of 24 m, with its graphs, the map with R2&#x27;s path and the list of what happened"></a></p>

For a closer look, download its bag and open it in
[Lichtblick](https://github.com/lichtblick-suite/lichtblick) (free, no account) to see the run on a
timeline: R2 and the lidar in 3D, the speed and turn asked against what R2 really did, every distance
sensor and why the navigator decided each thing. The layout, R2's 3D model and a guide to tune the
navigation with it: [tools/lichtblick](https://github.com/BeskarCode/ROS2D2/tree/main/tools/lichtblick).

<p align="center"><a href="https://github.com/BeskarCode/ROS2D2/tree/main/tools/lichtblick"><img src="media/lichtblick-run.gif" alt="A run in Lichtblick: R2 and the lidar in 3D, speed and turn asked against measured, the Pico sensors and the navigator&#x27;s reason"></a></p>

## Hardware

What ROS2D2 adds to your droid and how it connects: [HARDWARE.md](HARDWARE.md). Everything to buy, in sections, down to
the screws: **[BOM.md](BOM.md)** ([en castellano](BOM_es.md)).

<p align="center"><a href="HARDWARE.md"><img src="media/hardware.png" alt="How the ROS2D2 hardware connects"></a></p>

The Pico sensor board ([`hardware/r2_pico_carrier`](hardware/r2_pico_carrier)) can be ordered already assembled: Gerbers,
BOM, placement and the KiCad design are in [ROS2D2-pico-carrier](https://github.com/BeskarCode/ROS2D2-pico-carrier).

### The box

The Raspberry Pi, the Pico sensor board and the 24 → 5 V converter go in a 3D-printed rack box
(64 × 95 × 160 mm, version 5): the sensors plug in from outside through bays in its face, the XT60 and the
switch sit on a fixed front, a battery meter under the display, straight USB-C and micro-HDMI under the Pi (no angled plugs), places for the
IMU in its base, and removable ears mount it standing or lying down. STL, print guide
([ES](hardware/ros2_box_rack_v5/print_guide/GUIA_IMPRESION.md) · [EN](hardware/ros2_box_rack_v5/print_guide/PRINT_GUIDE.md))
and step-by-step assembly ([ES](hardware/ros2_box_rack_v5/MONTAJE.md) · [EN](hardware/ros2_box_rack_v5/ASSEMBLY.md)) in
[`hardware/ros2_box_rack_v5`](hardware/ros2_box_rack_v5). The previous versions stay in
[`hardware/ros2_box_rack_v4`](hardware/ros2_box_rack_v4) (the same box without the meter) and
[`hardware/ros2_box_rack_v3`](hardware/ros2_box_rack_v3).

<p align="center"><a href="hardware/ros2_box_rack_v5"><img src="hardware/ros2_box_rack_v5/assembly/img/assembled_led.png" alt="The ROS2D2 rack box, LED face" width="440"></a>
<img src="hardware/ros2_box_rack_v5/assembly/img/wall_led_printed.jpg" alt="The LED face printed in one go with the AMS, lenses included, with the battery meter in" width="260"></p>

### Sensor mounts

Tilting mounts for the HC-SR04 and the VL53L0X, adjustable in 10° steps from −30° to +90°:
[`hardware/sensor_mounts`](hardware/sensor_mounts).

<p align="center"><a href="hardware/sensor_mounts"><img src="hardware/sensor_mounts/renders/mounted_hc.png" alt="HC-SR04 tilting mount" width="300"></a></p>

### Where to put the sensors

Where the 9 sensors go on R2 (based on Baddeley's MK3 plans): under the skirt, like the lidar,
in the leg booster caps and behind the outer feet. What each sensor sees, how high it goes, and the blind spots still to be
covered: [Sensor placement guide](hardware/sensor_mounts/SENSOR_PLACEMENT_GUIDE.md)
([en español](hardware/sensor_mounts/GUIA_COLOCACION_SENSORES.md)). The layout is being tried out:
the sensors are not mounted like this yet.

<p align="center"><a href="hardware/sensor_mounts/SENSOR_PLACEMENT_GUIDE.md"><img src="hardware/sensor_mounts/img/guide_plan_top.svg" alt="Where each sensor goes on R2, from above" width="440"></a> <a href="hardware/sensor_mounts/SENSOR_PLACEMENT_GUIDE.md"><img src="hardware/sensor_mounts/img/guide_plan_view.svg" alt="What the lidar and the sensors cover, with the blind spots in red" width="440"></a></p>

<p align="center"><a href="hardware/sensor_mounts/SENSOR_PLACEMENT_GUIDE.md"><img src="hardware/sensor_mounts/img/guide_plan_side.svg" alt="How high each sensor goes, from the side" width="560"></a></p>

## Packages ([`ros2_ws/src`](ros2_ws/src))

<div align="center">

| Package | Node | What it does |
|---|---|---|
| [`r2_camera`](ros2_ws/src/r2_camera) | `camera_node` | USB or network (ESP32-P4 dome) camera, one instance per camera |
| [`r2_vision`](ros2_ws/src/r2_vision) | `face_detector` | OpenCV YuNet face detector, closest face first |
| [`r2_dome_tracker`](ros2_ws/src/r2_dome_tracker) | `dome_tracker` | Dome speed from the face position (control law tuned on the droid) |
| [`r2_shadow_bridge`](ros2_ws/src/r2_shadow_bridge) | `mega_bridge`, `foot_calibrate` | The only node that talks to the Mega over USB serial; the feet move only in autonomous mode (PS + L2 on the foot controller), the dome with face tracking on (PS + L2 on the dome controller) or an automatic mode on |
| [`r2_imu_bno085`](ros2_ws/src/r2_imu_bno085) | `bno085_node` | Adafruit BNO085 in UART-RVC mode on a Pi UART: orientation fused by the chip, no compass |
| [`r2_imu_bno085_cpp`](ros2_ws/src/r2_imu_bno085_cpp) | `bno085_node` | The same BNO085 node in C++, the default (2 % CPU on the Pi 4 instead of 10 %; `imu_impl:=python` for the other) |
| [`r2_sensors`](ros2_ws/src/r2_sensors) | `sensors` (`sensor_tf`, `scan_crop` and `lidar_motor` in one process; each also runs alone), `fake_lidar` | Where the lidar and the distance sensors (VL53L0X, HC-SR04 on a Pico) sit, from `sensors.yaml` (edited in the web console: Setup → Sensors), on `/tf_static`; the lidar's `/scan` cut to what the droid does not hide; a pretend lidar with `lidar:=sim` |
| [`r2_pico_bridge`](ros2_ws/src/r2_pico_bridge) | `pico_bridge`, `fake_pico` | Talks to the Raspberry Pi Pico that reads the distance sensors (`firmware/r2_pico_sensors`, on `/dev/r2-pico`): sends it the sensors and pins from `sensors.yaml` (again on every save), publishes `/range/<name>` for each sensor that answers and `/pico/state` (JSON) for the console. Not started with `sim:=true` (the simulator has its own `/range`) or `pico:=false`. Flash the Pico from the PC with `firmware/r2_pico_sensors/flash.sh` |
| [`r2_nav`](ros2_ws/src/r2_nav) | `nav` (`navigator`, `follow` and `wander` in one process; each also runs alone), `dead_reckoning` | The automatic modes: go to a point, go forward, patrol and free roam (`navigator`, with `wander` choosing where patrol and free roam go, the stops and the dome), follow a colour, come here and gestures (`follow`); `explore`, in a process of its own while there is a map, picks where Explore goes next; they stop for anything the lidar or the distance sensors see in their way |
| [`r2_sim`](ros2_ws/src/r2_sim) | `sim_world`, `fake_mega` | Simulator: rooms, a pretend R2 and a pretend Mega, to try the modes and the console without a droid (`sim:=true`) |
| [`r2_web`](ros2_ws/src/r2_web) | `web_console` | Web console on port 8080: cameras, faces, 3D dome, camera and sensor setup |
| [`r2_bringup`](ros2_ws/src/r2_bringup) | | Launch files: `ros2 launch r2_bringup dome_tracker.launch.py` |

</div>

## Raspberry Pi setup

Ubuntu Server 24.04 (64-bit) on a Pi 4, then:

```
sudo bash setup/setup_r2_brain.sh
```

It installs ROS 2 Jazzy, the camera and web tools, and the serial port permissions.
Takes 1.5 to 2.5 hours, mostly waiting on the microSD: use a fast A2 card.

From then on, to put the code of this computer on the Pi (Git Bash on the computer):

```
PI=<your-user>@<pi-address> setup/deploy.sh              # every package, or name some: r2_web r2_nav
```

It copies `ros2_ws/src`, rebuilds what it copied and writes `~/r2_ws/VERSION` (the commit),
which the web console shows in Setup -> System.

So that the console can check GitHub for new Pico firmware and flash it (Setup -> System ->
Pico firmware), once, on the Pi as the ROS2D2 user (not root):

```
setup/install_pico_toolchain.sh
```

It installs `arduino-cli` with the Pico core and libraries (about 2 GB, a few minutes), a copy
of the repo's `firmware/` in `~/ros2d2-firmware`, and `/usr/local/sbin/r2-pico-flash` with a
sudoers rule for that one script. A build on a Pi 4 takes 2 to 3 minutes.

### Naming the USB devices (lidar, Mega, Pico)

ROS2D2 finds its USB serial devices by fixed names: `/dev/r2-mega`, `/dev/r2-lidar` and
`/dev/r2-pico`. Genuine Megas and the Pico get theirs on their own. The RPLIDAR C1's USB
adapter uses a common chip (CP210x) that a Mega clone can also have, so it is named by its
serial number, once:

```
./setup/r2-usb-names.sh                       # lists the ports: plug in the lidar and find its line
sudo ./setup/r2-usb-names.sh r2-lidar ttyUSB0 # the device now on ttyUSB0 is /dev/r2-lidar from now on
sudo systemctl restart r2d2
```

With `/dev/r2-lidar` present, the lidar starts with the droid (`lidar:=auto`) and its scan
shows in the web console (Sensors and Navigation). Its driver runs in its own service,
`r2d2-lidar` (installed by `setup_r2_brain.sh`): udev starts it when the lidar is plugged in and
systemd stops it when it is unplugged, so the lidar comes back on its own after being unplugged,
without restarting the rest (`journalctl -u r2d2-lidar -f` to watch it). If `/etc/default/r2d2` still has
`sim:=true` or `lidar:=sim` in `R2D2_ARGS` (from testing without the lidar), take it out:
in the simulation the real lidar is not started. The same command names a Mega clone
(`r2-mega`).

### Ignoring a sensor (Setup → Sensors)

Each sensor's card has an in use / ignored switch (next to its eye). A sensor that gives false
readings can be ignored at once: navigation and follow stop using it within a second or two, but it
keeps measuring and its card still shows its reading, greyed, so you can see when it is back and
switch it on again. The switch saves only that sensor's `enabled` line in `sensors.yaml` (any other
change in the cards still waits for Save); it stays ignored after a restart. Ignoring the last thing
that looks ahead shows a warning: with nothing ahead, navigation does not move. An ignored lidar
keeps spinning as its motor setting says, but the modes treat R2 as having no lidar.

### The lidar's settings (Setup → Sensors)

The lidar's card in the web console also sets the lidar itself, kept in `sensors.yaml`:

- **motor**: `always` (the default), `with_modes` (spins only while an automatic mode is on; a mode
  that starts waits up to 5 s for the first scan, then drives as without a lidar; the motor stops
  5 s after the last mode goes off) or `off`. The `lidar_motor` node does it with the driver's
  `start_motor` / `stop_motor`.
- **scan mode**: the modes the lidar says it has (a C1: Standard, 16 m; DenseBoost, 40 m).
  Changing it, or **upside down**, restarts only `r2d2-lidar`.
- **blind sectors**: angles of the lidar's own view `scan_crop` ignores (R2's leg); they mirror with
  upside down, and show shaded on the top-down map.
- the lidar's **info**: model, firmware, hardware, health, mode, turns per second and points per turn.

The speed of a C1's motor cannot be changed: asked for 480, 900 or 1200 rpm it keeps turning at
about 10.5 turns per second. The info and the mode list come from `/lidar/info`, which our fork of
`sllidar_ros2` publishes (`SLLIDAR_COMMIT` in `setup/setup_r2_brain.sh`); without it the card shows
`unknown` and the two C1 modes. Our fork also makes `start_motor` resume the configured scan mode
and `stop_motor` really stop a C1.

## Test bench on a PC (Docker)

The same ROS 2 Jazzy in a container, with a video file or a webcam instead of the
dome camera and a fake Mega (a socat pty pair) instead of the real one:

```
docker build -t ros2d2-dev docker
docker run --rm -v <this folder>:/r2 -v <video folder>:/media ros2d2-dev \
    bash /r2/docker/bench.sh /media/video.mp4 25
```

With a webcam on Windows, `python docker/webcam_mjpeg.py 1` serves it as an MJPEG
stream (the same format as an ESP32-CAM) and opens a test page at
<http://localhost:8081/> with Start and Stop buttons. See the top of `docker/bench.sh`.

## Credits and contact

Questions, ideas and build reports: the [ROS2D2 thread on astromech.net](https://astromech.net/forums/showthread.php?47099)
or a GitHub issue.

ROS2D2 is created by **NandoMadrid** ([R2-D2 by NandoMadrid](https://www.astromechspain.com/droides/r2-d2-nandomadrid/)), member of [Astromech Spain](https://www.astromechspain.com).

## License

[MIT](LICENSE). Bundled third-party files keep their own licenses: three.js and Font Awesome
(`ros2_ws/src/r2_web/www/vendor`), and the YuNet face detection model from the
[OpenCV Zoo](https://github.com/opencv/opencv_zoo) (`ros2_ws/src/r2_vision/models`).
