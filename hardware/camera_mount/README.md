# Mounts for the dome camera

*En español: [README_es.md](README_es.md)*

For the OV5647 camera (Raspberry Pi Camera (B) Rev 2.0) and its Waveshare ESP32-P4-WIFI6 board. There are three mounts:

| Flat base, adjustable | Radar eye | Board |
|---|---|---|
| ![Flat base](renders/flat_photo.png) | ![Radar eye](renders/eye_photo.png) | ![Board](renders/board_photo.png) |

## Flat base

It screws to any flat surface with 2 M3 screws. Loosen them and the camera turns 30° each way. The 2 screws in the ears tilt it up to 40° each way, in 10° steps.

## Radar eye

For a clear ball, 10 cm across. The ring is **glued to the inside**, so no screw goes through the ball. The camera screws from behind to the 4 feet of the ring, through its own holes, and comes off whenever you need it.

<p align="center"><img src="img/plan_radar_eye.svg" alt="How the camera sits inside the radar eye" width="860"></p>

![The parts of the radar eye](renders/eye_exploded.png)

1. Make a **14.8 mm** hole in the ball, where the camera has to look.
2. Fit the 4 M2 inserts in the feet of the ring.
3. Glue the ring inside, centred on the hole. Use epoxy: superglue leaves a white haze on clear plastic. Keep the feet level, two at the top and two at the bottom, so that the picture is upright.
4. Focus the camera and plug in the ribbon.
5. Screw the camera to the feet with 4 M2 × 6 screws. The lens sits flush with the ball.

**If your lens is longer** and sticks out, put spacers between the feet and the camera (there are 0.5, 1 and 2 mm ones) and screws that much longer: with 2 mm of spacers, M2 × 8.

The ring is made for a ball with a 0.7 mm wall and a lens 14 mm wide that stands 21 mm off its board. If yours is different, change `ball_d`, `ball_t`, `lens_d` and `lens_h` in `camera_mount.scad` and export it again.

## Board

It goes in by the USB end and down until it clicks, with no screws. There is room underneath for soldered pins. The holder is fixed with 2 countersunk M3 screws.

## What to print

Every part prints without supports, the way it comes in the STL.

| STL | Mount |
|---|---|
| `stl/flat_base.stl`, `stl/flat_cradle.stl` | Flat base |
| `stl/eye_ring.stl` | Radar eye |
| `stl/eye_spacers.stl` | Spacers for the radar eye, only if needed |
| `stl/board_holder.stl` | Board |

## Screws

| Mount | Screws | Inserts |
|---|---|---|
| Flat base | 4 M2 × 6 (camera), 2 countersunk M3 × 10 (ears), 2 M3 for the surface | 2 M3 × 5.7 |
| Radar eye | 4 M2 × 6 | 4 M2 × 4, 3.2 to 3.5 mm across |
| Board | 2 countersunk M3 | None |
