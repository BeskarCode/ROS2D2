# ROS2D2: bill of materials

*En castellano: [BOM_es.md](BOM_es.md)*

Everything you need, in sections. Only the first one is a must; add the others when you want them.

What your droid already has is not here: the Arduino Mega with Shadow or Padawan360, the motors and their
controllers, the battery and its 5 V supply, and the remote. How it all connects: [HARDWARE.md](HARDWARE.md).

| Section | What you get | Do you need it? |
|---|---|---|
| [1 · The brain and the lidar](#1--the-brain-and-the-lidar) | R2 drives on his own | Yes, start here |
| [2 · Lidar mount](#2--lidar-mount) | The lidar on the front leg | Yes, this one or your own |
| [3 · Distance sensors](#3--distance-sensors) | He sees steps, low things and glass | Before using the modes near people or stairs |
| [4 · Pico board](#4--pico-board) | The sensors plug in, with no wiring by hand | Optional, handy with section 3 |
| [5 · Sensor mounts](#5--sensor-mounts) | Each sensor held and aimed | With section 3 |
| [6 · Dome camera](#6--dome-camera) | Faces, colours and gestures | Optional |
| [7 · The box (v5)](#7--the-box-v5) | Pi, Pico board and power in one box | Optional |

Quantities are for one droid. Screws and inserts are sold in bags: [the total is at the end](#screws-and-inserts-all-together).

## 1 · The brain and the lidar

| Qty | Part | Notes |
|---|---|---|
| 1 | Raspberry Pi 4, 4 GB | A Pi 5 works too |
| 1 | microSD card, 32 GB or more, A1 or A2 | Ubuntu Server and ROS 2 |
| 1 | Heatsink for the Pi, or a small fan | It works hard with the cameras on |
| 1 | Slamtec RPLIDAR C1 | It comes with its USB adapter and cable |
| 1 | Adafruit BNO085 IMU (product 4754) | How much R2 turns, and whether he is level |
| 4 | Female-female Dupont wires | IMU to the Pi: 3V3, GND, P0 and data. Solder the IMU's pins first |
| 1 | USB A to B cable | Pi to the Mega ADK. If your Mega has another socket, the cable for that one |
| 1 | USB-C cable or lead for the Pi's power | From the 5 V your droid already has: 3 A for a Pi 4, 5 A for a Pi 5 |
| 1 | Fuse holder with a 3 A fuse | On that 5 V wire, for a Pi 4 |

## 2 · Lidar mount

Printed: [`hardware/lidar_mount`](hardware/lidar_mount) (base and one of the U's).

| Qty | Part | Notes |
|---|---|---|
| 4 | M2.5 screws | Lidar to its base |
| 2 | M3 countersunk screws | Mount to the droid, length to suit |
| 2 | M4 × 16 bolts with wing nuts | They set the tilt |

## 3 · Distance sensors

| Qty | Part | Notes |
|---|---|---|
| 1 | Raspberry Pi Pico 2 | It reads the sensors and hands them to the Pi |
| 2 | 1 × 20 male pin headers | If your Pico comes without pins. Solder them facing down |
| 1 | USB A to micro-USB cable, **with data** | Pico to the Pi |
| 4 | VL53L0X laser modules (GY-530, with XSHUT pin) | Close things and steps |
| 5 | HC-SR04 ultrasonic sensors | Glass, mirrors and matt black |
| 9 | Cables, up to 1 m each | 5 wires for each VL53L0X, 4 for each HC-SR04. With the board of section 4, female-female Dupont |

**Without the board of section 4** you also need, for each HC-SR04, one 1 kΩ and one 2 kΩ resistor: its ECHO pin gives
5 V and the Pico only takes 3.3 V. Wire by wire: [the diagram](firmware/r2_pico_sensors/wiring.svg). Keep the VL53L0X
wires under 50 cm in that case.

## 4 · Pico board

The board comes with its connectors, resistors, LEDs and button soldered. **The Pico, the display, the sensors and
the cables do not come with it.**

| Qty | Part | Notes |
|---|---|---|
| 1 | Pico board, assembled | Order it with [these files](https://github.com/BeskarCode/ROS2D2-pico-carrier) (JLCPCB or PCBWay). The minimum order was 5 boards |
| 1 | 0.96" OLED display, 128 × 64, SSD1306 or SSD1315, I2C, 4 pins | Pins in the order **GND-VCC-SCL-SDA**, and without its header soldered |
| 4 | M2 × 2.5 mm spacers | Optional, to hold the display |
| 2 | Wires for the 5 V terminal | From the droid's 5 V. A USB-C charger cable works too |
| | Everything in section 3 | Pico with its pins, sensors and cables |

## 5 · Sensor mounts

Printed: [`hardware/sensor_mounts`](hardware/sensor_mounts), 5 sets for the HC-SR04 and 4 for the VL53L0X.

| Qty | Part | Notes |
|---|---|---|
| 18 | M3 heat-set inserts | 2 per mount |
| 18 | M3 × 10 countersunk screws | The axle, 2 per mount |
| 18 | M3 countersunk screws | Mount to the droid, 2 per mount, length to suit |
| | Contact glue or thin double-sided tape | The sensor is glued to its cradle |

## 6 · Dome camera

Printed: [`hardware/camera_mount`](hardware/camera_mount), with its screws.

| Qty | Part | Notes |
|---|---|---|
| 1 | Waveshare ESP32-P4-WIFI6 board | It finds the faces itself and tells the Pi over WiFi |
| 1 | OV5647 camera, Raspberry Pi Camera (B) type | Manual focus: set it at about 2 m |
| 1 | 15-to-22-pin camera ribbon | It comes in Waveshare's kit with the camera |
| 1 | USB-C cable | Power, from the 5 V you already have in the dome, and flashing it from a PC |

## 7 · The box (v5)

Printed: [`hardware/ros2_box_rack_v5`](hardware/ros2_box_rack_v5). Which files to print: [print guide](hardware/ros2_box_rack_v5/print_guide/PRINT_GUIDE.md).
Step by step: [assembly](hardware/ros2_box_rack_v5/ASSEMBLY.md).

It holds the Pi and the IMU of section 1 and the Pico board of section 4, with its display.

**To close it:**

| Qty | Part | Notes |
|---|---|---|
| 34 | M3 heat-set inserts, 5.7 mm long | For a 4.0 mm hole |
| 4 | M2.5 heat-set inserts, 5 mm long | For a 3.6 mm hole: the Pi's |
| 24 | M3 × 8 countersunk screws | Shell, face, ears and blanks |
| 8 | M3 × 6 button head screws | Pico board, back frame and HDMI |
| 2 | M3 × 6 socket head screws | Converter |
| 2 | M3 × 10 button head screws, with 2 M3 nuts | XT60 |
| 4 | M2.5 × 6 screws | The Pi, into its inserts |
| 4 | M2.5 × 6 screws | The IMU: straight into the plastic, no inserts |
| 4 | M4 × 12 screws | Ears to the droid, or what your droid needs |

**Power and connectors:**

| Qty | Part | Notes |
|---|---|---|
| 1 | XT60E-F panel connector | Where the power comes in |
| 1 | KCD1 rocker switch | For a 19.2 × 13 mm hole |
| 1 | Panel battery meter | Bezel up to 61 × 33 mm, and rated for **your** battery. Print `meter_test.stl` first, to try it in |
| 1 | Converter to 5 V | The box has room for a 63.7 × 57.6 × 22 mm one (RCNUN). **Only if you feed the box from the battery**: its input has to suit yours (ours is 24 V). If you bring it the droid's 5 V, you don't need it |
| 1 | Straight USB-C lead to bare wires, 15-20 cm | 5 V to the Pi; instead of the power cable of section 1 |
| 1 | Straight micro-USB to USB-A cable, about 30 cm, with data | Pico to the Pi; instead of the one in section 3 |
| | 0.5 mm² wire for the 5 V, 1 mm² from the battery | |

**Optional:**

| Qty | Part | Notes |
|---|---|---|
| 1 | FPC HDMI kit: straight micro-HDMI head, ribbon and HDMI A female board | A monitor socket on the back |
| 1 | 30 × 30 × 7 mm fan, 5 V, with 4 M3 × 12 screws and 4 M3 nuts | With `shell_fan.stl`. If you don't fit it, `fan_grille.stl` closes its opening |
| 4 | M3 screws and 4 M3 inserts, for the cradle or a tray | M3 × 12 for the cradle and the raised tray, M3 × 8 for the flat one. In place of ears |
| 1 | 20 mm velcro strap | With either tray |

**To print it:** PETG. The LED lenses, in translucent PLA or clear PETG.

## Screws and inserts, all together

With the lidar mount, the 9 sensor mounts and the box. Not counted: the box's optional parts and the screws that go into your droid's body.

| Qty | Part |
|---|---|
| 52 | M3 heat-set inserts (34 box, 18 sensor mounts) |
| 4 | M2.5 heat-set inserts (box) |
| 24 | M3 × 8 countersunk (box) |
| 18 | M3 × 10 countersunk (sensor mounts) |
| 8 | M3 × 6 button head (box) |
| 2 | M3 × 6 socket head (box) |
| 2 | M3 × 10 button head and 2 M3 nuts (box) |
| 8 | M2.5 × 6 (box: 4 for the Pi, 4 for the IMU) |
| 4 | M2.5 (lidar) |
| 2 | M4 × 16 with wing nuts (lidar) |

**Tools:** a soldering iron with a tip for heat-set inserts, a 3D printer, a caliper and hex keys.
