# ROS2D2 hardware

What ROS2D2 adds to an R2-D2 that already runs ShadowMD, and how it connects. Grey: the droid as
it was ([ShadowMD Lite](https://github.com/BeskarCode/ShadowMDLite) or the classic Shadow MD, [SHADOW_MD_EEBEL](https://github.com/BeskarCode/SHADOW_MD_EEBEL), on the Mega ADK, MarcDuino/BetterDuino, Sabertooth, SyRen, battery, controllers).
Teal: what ROS2D2 adds. Dashed: ordered, to buy or not fitted yet.
The software that runs on it: [SOFTWARE.md](SOFTWARE.md).

![How the ROS2D2 hardware connects](media/hardware.png)

## Bill of materials

**To build it, use the parts list in sections: [BOM.md](BOM.md)** ([en castellano](BOM_es.md)), with the screws, inserts,
connectors and cables of each part.

**This is an inventory of what we are using, not a shopping list:** ROS2D2 already runs inside the
droid and is still being tuned there. Only what we add to a ShadowMD droid. Status as of 20 December 2026; prices only where we have
paid or checked them.

### Brain

| Part | Qty | What for |
|---|---|---|
| Raspberry Pi 4 Model B, 4 GB | 1 | ROS 2, the web console, its own *R2D2* WiFi; the one in the droid today |
| Raspberry Pi 5, 8 GB (**optional**) | 1 | A second box with more room: the optional Nav2; never on at the same time as the Pi 4 |
| microSD card, 32 GB or more (A1/A2) | 1 | Ubuntu Server 24.04 + ROS 2 |
| Heatsink or a case with a fan | 1 | The Pi works hard with the cameras on |

### Dome camera

| Part | Qty | What for |
|---|---|---|
| Waveshare ESP32-P4-WIFI6 (ESP32-P4 + ESP32-C6 for the WiFi, 32 MB flash, 32 MB PSRAM) | 1 | Finds faces or a colour itself and sends the Pi only where they are; video only while you tune it from the console (`firmware/r2_domecam_p4`) |
| OV5647 camera, Raspberry Pi Camera (B) Rev 2.0 type: 5 MP, 60.6° diagonal (about 50° wide), manual focus | 1 | MIPI-CSI; focus it by hand at about 2 m |
| 15-to-22-pin MIPI-CSI ribbon | 1 | The OV5647 has a 15-pin ribbon, the board a 22-pin socket (it comes in Waveshare's kit) |

**The ESP32-S3 camera is obsolete.** We tried an ESP32-S3 N16R8 CAM (and an XIAO ESP32S3 Sense)
with OV2640 and OV5640 modules (`firmware/r2_domecam`): it is not powerful enough. On real
frames (backlit, dim room, small faces) it found almost no faces, the picture was poor, and
detecting while sending video halved its speed. We have abandoned that line: only the ESP32-P4
camera is supported. The old sketch stays in the repo for reference, with no more fixes.

### Sensors

| Part | Qty | What for | Price |
|---|---|---|---|
| Slamtec RPLIDAR C1 (with USB adapter and cable) | 1 | Map and obstacles; on the front leg, looks ahead only | ~€70 (AliExpress, Oct 2026) |
| VL53L0X time-of-flight module (with XSHUT) | 4 | Close obstacles and steps; on the Pico | |
| HC-SR04 ultrasonic | 5 | Glass, mirrors and matt black; front and back; on the Pico | |
| Adafruit BNO085 IMU (ref. 4754) | 1 | Turn rate for the automatic modes' turns, tilt and impacts; on the Pi's UART3 (UART-RVC, 100 Hz), in the Pi box | |
| DFRobot DF2301QG-EN | 1 | Offline voice commands; Pi I2C (not connected yet) | |

### Our own boards

| Part | Qty | What for | Price |
|---|---|---|---|
| Raspberry Pi Pico 2 | 1 | Reads the distance sensors, sends them to the Pi over USB (`firmware/r2_pico_sensors`) | |
| Pico 2 carrier board ([`hardware/r2_pico_carrier`](hardware/r2_pico_carrier), [Gerbers and order files](https://github.com/BeskarCode/ROS2D2-pico-carrier)), assembled by JLCPCB: **optional** | 1 (order of 5) | Joins all the sensors to the Pico: connectors, I2C repeater, one LED per sensor, OLED. Without it, wire the sensors to the Pico by hand | |
| 0.96" SSD1306 I2C OLED, 128×64 | 1 | Sensor status on the Pico board (only with the board) | |
| Servo hub (our own board), assembled by JLCPCB | 1 (order of 5) | The dome's 16 servos with their own 5-6 V supply | |

### Dome position

| Part | Qty | What for |
|---|---|---|
| Chihai CHR-GM37-520 gear motor with encoder, 24 V, 510 rpm, 1:18.8 | 1 | Replaces the dome motor: the encoder tells how far it turned (arrived, on the bench, not fitted yet) |
| KY-003 Hall sensor + magnet | 1 | Marks the front of the dome (home) (not fitted yet) |

### Power

| Part | Qty | What for |
|---|---|---|
| 24 → 5 V converter, 6 A (proposed: Mean Well RSD-30G-5) | 1 | The Pi and the Pico board, apart from the dome's 5 V |
| Fuse holder + 3 A fuse | 1 | Protects the 5 V output |

### Cables

| Part | Qty | What for |
|---|---|---|
| USB A → B | 1 | Pi → Mega ADK (`ROS:FOOT`, `ROS:DOME`, sounds) |
| USB A → micro-USB (data) | 1 | Pi → Pico 2 |
| Lidar USB (comes with the adapter) | 1 | Pi → RPLIDAR C1 |
| Dupont leads | 4 | Pi → BNO085 (3V3, GND, P0, UART3 RX) |
| Dupont or JST leads for I2C | | Pi → DF2301QG |
| 4-6 wire cable, ≤ 1 m per sensor | 9 | Pico board → VL53L0X and HC-SR04 |

### Optional, later

| Part | What for |
|---|---|
| VL53L5CX | 8×8-zone time-of-flight for low obstacles, if the VL53L0X fall short |
| Microphone array | Tell where a sound comes from |

Photo credits are at the foot of the diagram.
