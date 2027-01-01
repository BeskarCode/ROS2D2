# hardware

*En castellano: [README_es.md](README_es.md)*

The parts of ROS2D2 you print or order. The full parts list (Pi, sensors, cables, screws...) is in
[BOM.md](../BOM.md). The printed parts are also on Thingiverse, in the [ROS2D2 collection](https://www.thingiverse.com/Magodcito/collections/44491354/things).

| Folder | What it is |
|---|---|
| [`ros2_box_rack_v5`](ros2_box_rack_v5) | **The current box, v5** (64 × 95 × 160 mm): the v4 with a **battery meter** in its face, under the display, and an LED face printed with its lenses (AMS). New main face and cradle; a v4 base works with one more hole. To hold it in the R2: ears, a cradle with tabs or two trays with a velcro strap. STL, print guide and step-by-step assembly (OpenSCAD sources and their tests) |
| [`ros2_box_rack_v4`](ros2_box_rack_v4) | The previous box, v4 (64 × 95 × 160 mm): like v3, with 30 mm under the Pi for a straight USB-C and a straight micro-HDMI (no angled plugs), the switch on the Pico side and two places for the BNO085 IMU in its base. STL, print guide and step-by-step assembly (OpenSCAD sources and their tests) |
| [`ros2_box_rack_v3`](ros2_box_rack_v3) | The box before that, v3 (62 × 95 × 145 mm) for the Raspberry Pi, the Pico sensor board and the 24 → 5 V converter: sensor bays in its face, XT60 and switch on the front, removable ears. STL, print guide and step-by-step assembly (OpenSCAD sources and their tests) |
| [`r2_pico_carrier`](r2_pico_carrier) | The sensor board (KiCad): a Raspberry Pi Pico 2 with connectors for 4 VL53L0X and 5 HC-SR04, a status LED per connector, a 0.96" display and the DISPLAY button. Gerbers for JLCPCB and PCBWay in [ROS2D2-pico-carrier](https://github.com/BeskarCode/ROS2D2-pico-carrier) |
| [`r2_servo_hub`](r2_servo_hub) | Distribution board for the 16 dome servos (KiCad): their own 5-6 V supply so their current no longer goes through the BetterDuino, every S IN pin straight above its servo, reverse-polarity protection, resettable fuse, TVS and reserve capacitors. Schematic and renders; not made or tested yet |
| [`sensor_mounts`](sensor_mounts) | Printed mounts for the VL53L0X and the HC-SR04 on the droid, with tilt |
| [`camera_mount`](camera_mount) | Printed mounts for the dome camera: flat base, radar eye, and its board |
| [`lidar_mount`](lidar_mount) | A tilting mount for the RPLIDAR C1, hanging upside down, and a hanger to take it off without tools |
