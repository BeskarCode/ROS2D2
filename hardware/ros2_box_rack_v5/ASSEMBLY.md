<img src="../../media/ros2d2-logo.png" alt="ROS2D2" width="420">

# ROS2 rack box · Assembly instructions

[Versión en castellano](MONTAJE.md)

Rack box, v5: the Pico board, the Pi and the converter stand on edge, side by side. 64 × 95 × 160 mm (0.97 L), with no angled plug at all: under the Pi there is room for a straight USB-C and micro-HDMI. The Pi sits low and the converter high, so its heat does not rise into the Pi. It takes a Pi 4 or a Pi 5: only the back frame changes. OLED, logo and the sensors' bays are on the main face; XT60 and switch (this one on the Pico side) on the fixed front; the Pi's USB and an HDMI panel jack at the back. It mounts on the R2 standing or lying down, with removable ears. The screws go into inserts, except the XT60's (a nut) and the IMU's (straight into the plastic). Before printing, measure what the README lists.

| Assembled | From the back |
|---|---|
| ![](assembly/img/assembled.png) | ![](assembly/img/assembled_back.png) |

**Up-to-date guide, STL and sources:** <https://github.com/BeskarCode/ROS2D2/tree/main/hardware/ros2_box_rack_v5>

## Size next to the R2

<img src="assembly/img/scale_en.svg" alt="Size next to the R2" width="420">

## Inside (no shell)

![](assembly/img/interior.png)

## Exploded view

![](assembly/img/exploded.png)

## Hardware and parts

### Printed parts

| Part | |
|---|---|
| `stl/wall_multicolor_bambu.3mf` | Main face with the logo in 4 colours (AMS: white, navy, blue, grey) |
| `stl/wall_monocolor.stl` | or: single-colour main face, engraved logo |
| `stl/leds/wall_led_multicolor_bambu.3mf` | or: main face with a hole over each LED of the Pico board and one over the Pico's own (AMS: white, navy, blue, grey) |
| `stl/leds/wall_led_lenses_multicolor_bambu.3mf` | or: the LED face and its lenses in one print (AMS: white, navy, blue, translucent) |
| `stl/leds/wall_led_monocolor.stl` | or: the LED face in one colour, logo engraved |
| `stl/no_ams/wall_led_no_ams.stl` | or: the LED face without AMS, logo as 1.4 mm pockets, with its 3 fillings (no_ams/inlay_navy.stl, inlay_blue.stl, inlay_grey.stl) printed apart and glued in |
| `stl/leds/led_lenses.stl` | LED lenses (only with the LED face): 13 discs in translucent PLA (or clear PETG), 11 and 2 spares, flat on the bed |
| `stl/base.stl` | Base: floor, front (XT60, switch), back, central divider and the ear pockets |
| `stl/shell.stl` | Shell (roof + side) |
| `stl/ear.stl` | 5 mounting ears (4 and 1 spare), on edge |
| `stl/ear_blank.stl` | 5 blanks for the pockets without an ear (4, or 5 with the cradle) |
| `stl/frame_pi4.stl` | Back frame for the Pi 4 (Ethernet at the top) |
| `stl/frame_pi5.stl` | or: back frame for the Pi 5 (Ethernet at the bottom) |
| `stl/cradle.stl` | Optional, instead of the lower ears: the cradle screwed to the R2 (the box drops in standing, held by 3 tabs) |
| `stl/cradle_test.stl` | Optional: one corner of the cradle, to tune the fit first |
| `stl/meter_test.stl` | Optional: only the battery meter's window, to try yours before printing the main face |
| `stl/cradle_drill_template.stl` | Optional: template to mark the cradle's 4 holes on the chassis |
| `stl/tray_flat.stl` | Optional, instead of the cradle and the ears: low tray, no tabs, with a velcro strap (template: `tray_flat_drill_template.stl`) |
| `stl/tray_raised.stl` | Optional: the same idea, 40 mm up and 25 mm off the wall (template: `tray_raised_drill_template.stl`) |
| `stl/push_rod.stl` | DISPLAY push rod |
| `stl/shell_fan.stl` | Optional, instead of `shell.stl`: the shell with an opening for a 30 mm fan over the Pi (step 9) |
| `stl/fan_grille.stl` | Optional, only with `shell_fan.stl` and no fan: push-in grille that closes its opening (step 9) |

| Qty | Part | Step |
|---|---|---|
| 34× | M3 heat-set insert (5.7 mm long, 4.0 mm hole) | 1 |
| 24× | M3 × 8 countersunk screw (ISO 10642) | 6, 7, 8 |
| 8× | M3 × 6 button head screw (ISO 7380) | 3, 5 |
| 2× | M3 × 6 socket head cap screw (DIN 912) | 2 |
| 2× | M3 × 10 button head screw (ISO 7380) | 4 |
| 2× | M3 nut (DIN 934) | 4 |
| 4× | M2.5 × 6 screw | 3 |
| 4× | M4 × 12 screw (or what the R2's mount needs) | 8 |
| 4× | M2.5 heat-set insert (5 mm long, 3.6 mm hole) | 1 |

### Other parts

| Qty | Part |
|---|---|
| 1 | KCD1 rocker switch (panel hole 19.2 × 13 mm) |
| 1 | XT60E-F panel connector (AMASS) |
| — | 0.5 mm² wire for the 5 V to terminal J1, 1 mm² for the 24 V |
| 1 | micro-USB 2.0 to USB-A cable with a straight plug, about 30 cm (see «Plugs») |
| 1 | Straight USB-C male to bare wires (5 V to the Pi), 15–20 cm; 3 A for a Pi 4, 5 A for a Pi 5 (measure its plug: `usbc_straight`) |
| 1 | FPC HDMI kit: straight micro-HDMI head, flat ribbon and HDMI A female board (`hdmi_holder.stl` holds it on the back) |
| 1 | Optional (step 9): 30 × 30 × 7 mm 5 V fan (LD3007MS or similar) |
| 1 | Panel battery meter, bezel up to 61 × 33 mm (Supnova or similar), rated for your battery's voltage |
| 1 | Optional (step 9): Adafruit BNO085 IMU (product 4754), 4 M2.5 × 6 screws |

## Wiring

![](assembly/img/wiring_en.svg)

## Plugs: which way each cable goes

![](assembly/img/connectors_en.svg)

## 1 · Heat-set inserts

![](assembly/img/step1.png)

![](assembly/img/step1_pi.png)

**You need:** 34× M3 insert, 4× M2.5 insert

With the iron at about 220 °C press the inserts in straight and flush. There are two sizes and they don't swap: 34 M3 (5.7 mm long, 4.0 mm hole) and 4 M2.5 (5 mm long, 3.6 mm hole), the small ones. In the picture, M3 in gold and M2.5 in red.

- **M3** · main face, inside (8): 4 in the Pico board's columns, 2 in the bottom tabs and 2 in the top ones.
- **M3** · base, inside (6): 2 on top of the divider, 2 in the divider for the converter and 2 in the floor blocks.
- **M3** · back of the base, outside (4): 2 for the Pi's frame and 2 for the HDMI.
- **M3** · ear pockets, outside (16): 2 in each of the 8 pockets, 4 on the front and 4 on the back.
- **M2.5** · base (4): the Pi's 4 standoffs. They are the box's only M2.5.

## 2 · Converter onto the divider, high

![](assembly/img/step2.png)

**You need:** 2× M3 × 6 socket head

On edge, at the very top, its base plate against the divider, fins outwards, wires to the front: they go through the top pass in the divider to the Pico side. Its heat rises out of the roof without passing the Pi. Check its holes (`conv_holes`) with a caliper first.

## 3 · Raspberry Pi, frame and HDMI

![](assembly/img/step3.png)

**You need:** 4× M2.5 × 6, 4× M3 × 6

Pi 4 or Pi 5 on its 4 standoffs, low down, USB and Ethernet in the back window, USB-C at the bottom. Plug in the **straight** USB-C (5 V from the converter: its cable leaves forwards under the Pi and goes up by the front) and the FPC kit's **straight** head into HDMI 0: its ribbon folds towards the shell side and runs under the Pi, about 2 cm off the floor (over the floor IMU, clear of the divider one), to the back, then up to the panel jack. Neither is angled: there are 30 mm under the Pi. Screw on, from outside, the frame for your Pi (`frame_pi4` or `frame_pi5`) and the HDMI panel jack.

## 4 · XT60 and switch on the front

![](assembly/img/step4.png)

**You need:** 2× M3 × 10, 2× M3 nut

On the narrow front, which is part of the base, on the Pi's side: the male XT60, just above the Pi, from inside, its front showing through the opening and its flange against the front. Fit the 2 M3 screws from outside, through the holes and the flange, into the nuts behind. The switch goes high on the **Pico side**, over its board, where nothing is behind it (on the Pi side its terminals met the converter): it snaps in from outside. Solder and insulate the XT60's and the switch's wires first; the ones between them cross through the divider's top pass.

## 5 · Push rod and Pico board

![](assembly/img/step5.png)

**You need:** 4× M3 × 6

With the LED face, press a lens into each of the 11 holes from outside (the top one, by the USB, is the Pico's own LED and has no tube), its stem in, until it sits flush; if one is loose, a drop of glue. Slide the rod into its guide from inside. Before screwing, offer the board up without screws onto the 4 columns, parts towards the wall: it must sit on all four without rocking; if it rocks, a tube touches its LED: sand its tip. Then screw it on. If you ever use J4 (EXP), its cable goes round the PWR tube. Tighten the 5 V in terminal J1 and plug the straight micro-USB into the Pico: it goes straight up and bends under the roof towards the back. The sensors plug in later, from outside, through the face's bays.

## 6 · Main face onto the base

![](assembly/img/step6.png)

![](assembly/img/meter_wiring.png)

**You need:** 2× M3 × 8 countersunk

The 24 V go from the XT60 (Pi side) to the switch (Pico side) and back to the converter through the divider's top pass, by the front; the 5 V to terminal J1 cross through the divider's top pass and over the board. The battery meter clips in from outside, under the OLED: its positive joins the converter's IN+ wire (the one from the switch) and its negative the IN− one, so it goes off with the box. Take its two wires through the divider's top pass and down in front of the Pico board, by the fixed front. Screw the face on from under the floor.

## 7 · Shell

![](assembly/img/step7.png)

**You need:** 6× M3 × 8 countersunk

It is the roof and the side: the front stays with the base. Lower it from above and fit the 4 roof screws and the 2 side screws. Air comes in through the low vents (front and side, by the Pi) and leaves through the high ones and the roof.

## 8 · USB, ears and onto the R2

![](assembly/img/step8.png)

![](assembly/img/cradle.png)

**You need:** 16× M3 × 8 countersunk, 4× M4 × 12

Bring the micro-USB out of the notch in the back, down the outside, and plug its USB-A into a Pi USB port: it is the plug you see outside the box in the picture (it is not loose). Through it the Pi gets the sensor data and flashes the Pico firmware. Choose how the box sits: standing, with the 4 ears in the pockets by the floor, or lying on the shell's side, with the 4 in the pockets by that side. Each ear sits flush in its pocket with 2 M3 × 8 countersunk; the other 4 pockets take a blank with its 2 screws. Then screw the box to the R2 through the 4 lugs. **With the cradle (optional, standing):** instead of the lower ears, the box drops into `cradle.stl`, screwed to the chassis. Leave the 4 pockets by the floor without ears and empty, but the back one by the Pi, which takes a blank; the 4 pockets by the shell's side take blanks too (5 in all, each with 2 M3 × 8 countersunk; the ears' screws do). Once the cradle is off the printer, cut with a knife the 2 ties that join each of the 3 tabs to it. Lay `cradle_drill_template.stl` on the chassis with the arrow towards the front (XT60) and mark the 4 centres through its 2 mm holes. The 4 M3 inserts go in the chassis: drill it 4.0 mm (about 6 deep) and set them flush. Screw the cradle down from above with 4 M3 × 12 through the through holes of its 4 bosses (front and back only: nothing sticks out past the sides). Print `cradle_test.stl` first and try it with the box: if it goes in too hard or too loose, change `cradle_gap` in `params.scad` (0.4 mm free per side); if the tab does not click, `cradle_tooth` (1.5 mm); if the box is too hard to pull out or comes out by itself, `cradle_tooth_release` (35°). Lower the box straight in until it clicks; to take it out, pull it up firmly (or open the tabs with a finger). **With a tray (optional, standing):** `tray_flat.stl` goes right on the chassis, with 4 M3 × 8 and 1 mm free per side; `tray_raised.stl` lifts the box 40 mm and keeps it 25 mm off the wall, with 4 M3 × 12 and room for 3 mm of foam per side. Mark the 4 holes with its template and set the M3 inserts in the chassis, as with the cradle. Screw it down with the box out, pass a 20 mm velcro strap through the slots at the front and the back, put the box in without ears (blanks in the 8 pockets), either way round, and close the strap over the roof.

## 9 · Optional: fan and IMU

![](assembly/img/step9.png)

![](assembly/img/shell_fan.png)

![](assembly/img/fan_grille.png)

![](assembly/img/oled_imu.png)

**You need:** 4× M3 × 12, 4× M3 nut, 4× M2.5 × 6

With `shell_fan.stl` instead of `shell.stl`, the 30 mm fan goes on the side right over the Pi's processor, inside (blowing onto the Pi, screw from outside and the nut on the fan's side) or outside (it sticks out 7 mm; its wire goes in through the slot running up from the circle). Red to the Pi's pin 4 (5 V), black to pin 6 (GND). With the box lying on that side it is covered: use it with the box standing. **If you don't fit the fan**, close the opening with `fan_grille.stl`: it pushes in from outside, without screws, its longer side up. The BNO085 IMU goes in the base, under the Pi's back half, with 4 M2.5 × 6, straight into the plastic, where it lies flat: **on the floor** with the box standing, **on the divider** with the box lying; its wire goes to the Pi. Do it before step 3: with the Pi in place it is hard to reach. Upside down or a few degrees off does not matter: it is zeroed from the console. **Check it:** with R2 still on a flat floor, press **Level here** in the console's **Setup → IMU** (if R2 sways it saves nothing and asks you to **Level again**). Then press DISPLAY past US5: the display's **IMU** page (Pico firmware 0.4.0) should say *levelled* and read about 0° (left in the picture). If it says NOT CONNECTED (right), the Pi gets nothing from the IMU: check the wire and the port in Setup → IMU.
