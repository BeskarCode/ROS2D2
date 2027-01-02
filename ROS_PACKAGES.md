# ROS packages: what we use, what we modified and what is ours

*En castellano: [ROS_PACKAGES_es.md](ROS_PACKAGES_es.md)*

ROS2D2 stands on other people's work. This is what comes from the [ROS community](https://github.com/ros2), what we had to change,
and what we wrote for R2. How it all fits together: [SOFTWARE.md](SOFTWARE.md).

## Used as they are

| Package | What we use it for |
|---|---|
| [ROS 2](https://docs.ros.org) (`ros-base`: `rclpy`, `rclcpp`, `launch`, `tf2`, the standard messages) | The base of everything: Jazzy or Lyrical |
| [`rmw_cyclonedds_cpp`](https://github.com/ros2/rmw_cyclonedds) | How the nodes talk to each other |
| [`slam_toolbox`](https://github.com/SteveMacenski/slam_toolbox) | Makes the map from the lidar, and places R2 on a saved one |
| [`foxglove_bridge`](https://github.com/foxglove/foxglove-sdk) | Joins the web console to ROS (the default) |
| [`rosbridge_suite`](https://github.com/RobotWebTools/rosbridge_suite) (`rosbridge_server`, `rosapi`) | The alternative to `foxglove_bridge` (`web_bridge:=rosbridge`) |
| [`web_video_server`](https://github.com/RobotWebTools/web_video_server) | The cameras' video in the browser |
| [`vision_msgs`](https://github.com/ros-perception/vision_msgs) | The messages for detected faces and hands |
| [`rosbag2`](https://github.com/ros2/rosbag2) (mcap) | Records each run, to look at it later |
| [Nav2](https://github.com/ros-navigation/navigation2): planner, controller, behaviours, waypoints, collision monitor | **Optional, only on a Raspberry Pi 5 (8 GB).** The Pi 4 uses our own planner |

## Modified by us

| Package | What we changed | Where |
|---|---|---|
| [`sllidar_ros2`](https://github.com/Slamtec/sllidar_ros2) (Slamtec), the RPLIDAR C1 driver | It builds on Lyrical; it publishes `/lidar/info` (model, firmware, health, scan modes); starting the motor again keeps the chosen scan mode, and stopping it really stops a C1 | [Our fork](https://github.com/BeskarCode/sllidar_ros2) ([the changes](https://github.com/BeskarCode/sllidar_ros2/compare/27305eb4a39ebf0a549befb6099b0094035b1843...e61428a65853147cb989e438dd584060fa144adc)) |
| [`rf2o_laser_odometry`](https://github.com/MAPIRlab/rf2o_laser_odometry) (MAPIRlab), odometry from the lidar | Only so that it builds on newer ROS (CMake and `tf2` headers); the maths is untouched | [`setup_r2_brain.sh`](setup/setup_r2_brain.sh) applies it when installing. It is also in [our fork](https://github.com/BeskarCode/rf2o_laser_odometry), with two fixes from other contributors, and we have [proposed it to the original](https://github.com/MAPIRlab/rf2o_laser_odometry/pull/51) |
| [`laser_filters`](https://github.com/ros-perception/laser_filters) | A new filter for the lidar's false points by reflection. **R2 does not use this package**: its filters did not work for us, because along with the reflections they removed far walls or thin real things ([our measurements](https://github.com/BeskarCode/laser_filters/blob/rolling/README.md#results)). R2 has its own check in `r2_nav`, and from the same idea we made this filter for everyone else | [Our fork](https://github.com/BeskarCode/laser_filters), branch `reflection-filter` |

## Written by us

All of them have the MIT license and are in [`ros2_ws/src`](ros2_ws/src), except `bno08x_rvc`, which has its own repository.

| Package | What it does |
|---|---|
| [`r2_bringup`](ros2_ws/src/r2_bringup) | The launch file that starts everything |
| [`r2_camera`](ros2_ws/src/r2_camera) | The cameras: USB, or over the network (ESP32) |
| [`r2_vision`](ros2_ws/src/r2_vision) | Finds faces and the colour to follow (OpenCV, YuNet) |
| [`r2_dome_tracker`](ros2_ws/src/r2_dome_tracker) | Turns the dome towards a face |
| [`r2_shadow_bridge`](ros2_ws/src/r2_shadow_bridge) | The only node that talks to the Arduino Mega (Shadow MD) over USB |
| [`r2_imu_bno085_cpp`](ros2_ws/src/r2_imu_bno085_cpp) | BNO085 IMU in UART-RVC mode, in C++: the one that runs by default |
| [`r2_imu_bno085`](ros2_ws/src/r2_imu_bno085) | The same node in Python: the reference for the C++ one |
| [`bno08x_rvc`](https://github.com/BeskarCode/bno08x_rvc) | The IMU driver as a package of its own, for any robot: BNO080, BNO085 and BNO086 over a single serial wire. [Accepted in the ROS index](https://github.com/ros/rosdistro/pull/56631) (Jazzy and Lyrical) |
| [`r2_sensors`](ros2_ws/src/r2_sensors) | Where each sensor sits, and the lidar scan without what R2 itself hides (`scan_crop`) |
| [`r2_pico_bridge`](ros2_ws/src/r2_pico_bridge) | Talks to the Pico that reads the distance sensors |
| [`r2_nav`](ros2_ws/src/r2_nav) | The automatic modes, obstacle avoidance, odometry, route planner (A*) and run recorder |
| [`r2_sim`](ros2_ws/src/r2_sim) | A simulated room, R2 and Mega |
| [`r2_web`](ros2_ws/src/r2_web) | The web console |

Outside ROS, but part of the same system: the [firmware](firmware) of the Pico and of the dome camera
(ESP32), and the program of the Arduino Mega, either [ShadowMD Lite](https://github.com/BeskarCode/ShadowMDLite) (a fork of the original
Shadow MD) or [our version of the classic Shadow MD](https://github.com/BeskarCode/SHADOW_MD_EEBEL).

Thank you to everyone who writes and maintains the packages above.
