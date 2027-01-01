<img src="../../../media/ros2d2-logo.png" alt="ROS2D2" width="360"> <img src="../../../media/astromech-spain-logo-circular.png" alt="Astromech Spain" width="70">

# ROS2 rack box · Print guide

*En castellano: [GUIA_IMPRESION.md](GUIA_IMPRESION.md)*

Which files to print and when to pick one or another. Only for the rack box (`hardware/ros2_box_rack_v5`). Every file is in its `stl/` folder.

**Up-to-date version:** <https://github.com/BeskarCode/ROS2D2/tree/main/hardware/ros2_box_rack_v5>

## What to print

- **Always:** `base.stl`, `shell.stl` and `push_rod.stl`.
- **Shell with a fan opening (optional, instead of `shell.stl`):** `shell_fan.stl`. If you don't fit the fan, close it with `fan_grille.stl`.
- **Before the wall:** `meter_test.stl`, to try your battery meter in its window.
- **One main wall** out of the eight options (table below).
- **Lenses**, only if the wall you pick has LEDs: `leds/led_lenses.stl` for C, D and E; `leds/led_lenses_cone.stl` for F and G (the cone ones). H already has them.
- **One back frame:** `frame_pi4.stl` or `frame_pi5.stl`, for your Raspberry Pi.
- **HDMI on the back (optional):** `hdmi_holder.stl` or `hdmi_cover.stl`, or neither (see its section).
- **Ears and blanks:** 5 × `ear.stl` (4 and 1 spare) and 4 × `ear_blank.stl`.
- **Cradle for the R2 (optional, instead of the lower ears):** `cradle.stl` and one more `ear_blank.stl` (5).
- **Tray for the R2 (optional, instead of the cradle and of every ear):** `tray_flat.stl` or `tray_raised.stl`, and 8 × `ear_blank.stl`.
- **Connector blanks (optional):** those in `blanks/` for the connectors you don't use.

### Which wall?

| See the Pico board's LEDs? | Do you have an AMS? | Print |
|---|---|---|
| No | Yes | A · `wall_multicolor_bambu.3mf` |
| No | No | B · `wall_monocolor.stl` (engraved logo, one colour) |
| Yes | Yes | C · `leds/wall_led_multicolor_bambu.3mf` + lenses |
| Yes | No, but I want the logo in colour | D · `no_ams/wall_led_no_ams.stl` + 3 fillings + lenses |
| Yes | No, one colour is fine | E · `leds/wall_led_monocolor.stl` + lenses |
| Yes, and no supports (cone) | Yes | F · `leds/wall_led_cone_multicolor_bambu.3mf` + cone lenses |
| Yes, and no supports (cone) | No, one colour is fine | G · `leds/wall_led_cone_monocolor.stl` + cone lenses |
| Yes, with the lenses already in | Yes | H · `leds/wall_led_lenses_multicolor_bambu.3mf` |

PETG, 0.2 mm layers, 0.4 nozzle, no supports, unless said otherwise. The heat-set inserts and the screws are the same with any wall: see the assembly guide.

## Changes in v5 (if you already printed the v4)

- **New, `fan_grille.stl`:** a grille that closes the opening of `shell_fan.stl` without printing the shell again. It also fits the v4's `shell_fan.stl`.
- **Main wall (all, A to H):** a window for a battery meter under the OLED (bezel up to 61 × 33 mm). Print yours again. If you are not fitting a meter, stay with the v4.
- **Base:** only one hole in the floor changes. The v4 one works: drill a 3.4 mm hole, countersunk from below, 7.5 mm from the main wall's outer side and 81.7 mm from the front (the switch side).
- **Cradle (`cradle.stl` and `cradle_test.stl`):** open in front of the meter. The v4 one covers it. The drill template is the same.
- **Unchanged:** shell, push rod, frames, HDMI, ears, ear blanks, lenses, logo fillings and connector blanks.

## 1 · Main wall (pick one)

The large wall with the OLED window, the battery meter's, the DISPLAY button and the bays where the sensors plug in from outside. All eight have the same inserts and fit the base and the shell the same way: only the logo and the LEDs change.

### Battery meter test piece

<img src="img/meter_test.png" alt="Battery meter test piece" width="480">

**Files:** `stl/meter_test.stl`

**What it is:** Only the meter's window (58.3 × 28.1 mm) with the recesses for its two clips, the same as in the wall.

**When:** Before printing the wall: the meter has to go in and clip. Measure its depth with the wires too: there are 23.6 mm.

**How to print:** As it comes, recesses up.

### A · Wall with the logo in 4 colours

<img src="img/wall_multicolor.png" alt="A · Wall with the logo in 4 colours" width="480">

**Files:** `stl/wall_multicolor_bambu.3mf` · `stl/wall_multicolor.3mf`

**What it is:** Wall without LED holes, navy, blue and grey logo inlaid flush.

**When:** You have an AMS (or any multi-material) and don't need to see the board's LEDs.

**How to print:** Logo face on the bed. AMS: 1 white, 2 navy, 3 blue, 4 grey. `_bambu.3mf` for Bambu Studio; the generic `.3mf` for other slicers.

### B · Single-colour wall

<img src="img/wall_monocolor.png" alt="B · Single-colour wall" width="480">

**Files:** `stl/wall_monocolor.stl`

**What it is:** The same wall, with the logo engraved 1 mm instead of inlaid.

**When:** No AMS and no need for the LEDs. The easiest one to print.

**How to print:** Logo face on the bed, one filament.

### C · LED wall, logo in 4 colours

<img src="img/wall_led_multicolor.png" alt="C · LED wall, logo in 4 colours" width="480">

**Files:** `stl/leds/wall_led_multicolor_bambu.3mf` · `stl/leds/wall_led_multicolor.3mf`

**What it is:** A hole over each of the Pico board's 10 LEDs (VL1–VL4, US1–US5, PWR), with a tube inside down to the LED, and one over the Pico's own LED. Each mouth has a 0.4 mm chamfer.

**When:** You want to see from outside which sensors are active, and you have an AMS.

**How to print:** Logo face on the bed. AMS: 1 white, 2 navy, 3 blue, 4 grey. Needs the lenses.

### D · LED wall without AMS

<img src="img/wall_led_no_ams.png" alt="D · LED wall without AMS" width="480">

**Files:** `stl/no_ams/wall_led_no_ams.stl`

**What it is:** Wall C with the logo as 1.4 mm pockets, filled with parts printed apart. Same tubes, lenses and inserts as C.

**When:** You want the LEDs and the logo in colour, but your printer has no AMS.

**How to print:** White, logo face on the bed. Needs the 3 fillings and the lenses.

### D · Fillings for the logo

<img src="img/inlays.png" alt="D · Fillings for the logo" width="480">

**Files:** `stl/no_ams/inlay_navy.stl` · `stl/no_ams/inlay_blue.stl` · `stl/no_ams/inlay_grey.stl`

**What it is:** Navy: "ROS". Blue: "2D2" and the 12 dots. Grey: the dots' frame, widened inwards to 1.7 mm (1.2 under the bottom row) so it prints and handles. 1.4 mm thick (7 layers), 0.3 mm of play per side in the pocket and 0.1 mm less per side on each filling, flush with the wall.

**When:** Only with wall D.

**How to print:** One plate per colour, visible face on the bed, 0.2 mm layers, no brim. They come out in place and mirrored: turn them over, press them into their pockets and fix them with a drop of cyanoacrylate.

### E · Single-colour LED wall

<img src="img/wall_led_monocolor.png" alt="E · Single-colour LED wall" width="480">

**Files:** `stl/leds/wall_led_monocolor.stl`

**What it is:** Wall C with the logo engraved 1 mm.

**When:** You want the LEDs, no AMS, one colour is fine.

**How to print:** Logo face on the bed, one filament. Needs the lenses.

### LED lenses

<img src="img/led_lenses.png" alt="LED lenses" width="480">

**Files:** `stl/leds/led_lenses.stl`

**What it is:** 13 discs (11 and 2 spares) that drop into the mouth of each hole, flush with the wall, with 0.15 mm of play; the rim carries the mouth's chamfer. If one is loose, a drop of glue.

**When:** With any LED wall: C, D or E.

**How to print:** Translucent PLA (or clear PETG), discs flat on the bed.

### F · Cone LED wall, logo in 4 colours

<img src="img/wall_led_cone_multicolor.png" alt="F · Cone LED wall, logo in 4 colours" width="480">

**Files:** `stl/leds/wall_led_cone_multicolor_bambu.3mf` · `stl/leds/wall_led_cone_multicolor.3mf`

**What it is:** Wall C, but each lens recess ends in a 45° cone from Ø 4.9 down to the tube (Ø 3.4) instead of a flat 1.25 mm ceiling printed in mid-air. From outside it looks the same.

**When:** You want the LEDs with an AMS and clean holes with no supports. A proposal: not printed yet.

**How to print:** As C. Needs the cone lenses, not the flat ones.

### G · Single-colour cone LED wall

<img src="img/wall_led_cone_monocolor.png" alt="G · Single-colour cone LED wall" width="480">

**Files:** `stl/leds/wall_led_cone_monocolor.stl`

**What it is:** Wall F with the logo engraved 1 mm.

**When:** You want the LEDs with no supports, no AMS, one colour is fine. A proposal: not printed yet.

**How to print:** Logo face on the bed, one filament. Needs the cone lenses.

### Cone lenses

<img src="img/led_lenses_cone.png" alt="Cone lenses" width="480">

**Files:** `stl/leds/led_lenses_cone.stl`

**What it is:** 13 lenses (11 and 2 spares): the disc flush with the wall and under it the same cone as the recess, with 0.1 mm of play on the diameter; they centre themselves and lead the tube's light to the face.

**When:** Only with walls F and G (they don't fit C, D or E).

**How to print:** Translucent PLA, disc on the bed, cone up.

### H · LED wall with its lenses, one print

<img src="img/wall_led_lenses_multicolor.png" alt="H · LED wall with its lenses, one print" width="480">

**Files:** `stl/leds/wall_led_lenses_multicolor_bambu.3mf` · `stl/leds/wall_led_lenses_multicolor.3mf`

**What it is:** Wall C with the 11 lenses printed at the same time, flush and 0.8 mm thick. The logo has two colours: the dots' frame goes from grey to navy, so everything fits in 4 filaments.

**When:** You have an AMS and don't want to press the lenses in. Already printed in PLA, with the meter in.

**How to print:** Logo face on the bed, no supports. AMS: 1 white, 2 navy, 3 blue, 4 translucent. All of the same material (all PLA or all PETG): PLA and PETG bond badly. Create the 4 filaments in Bambu Studio before opening it; the notice about loading geometry only is normal.

## 2 · Common parts (always)

The same with any wall.

### Base

<img src="img/base.png" alt="Base" width="480">

**Files:** `stl/base.stl`

**What it is:** Floor, narrow front (XT60, switch and vent), back, central divider (Pi and converter) and the ear pockets.

**When:** Always.

**How to print:** Floor on the bed.

### Shell

<img src="img/shell.png" alt="Shell" width="480">

**Files:** `stl/shell.stl`

**What it is:** Roof and side in one piece that slides down from above; the front stays with the base.

**When:** Always, unless you print `shell_fan.stl`.

**How to print:** Roof on the bed.

### Shell with a fan opening

<img src="img/shell_fan.png" alt="Shell with a fan opening" width="480">

**Files:** `stl/shell_fan.stl`

**What it is:** The same shell, with an opening for a 30 × 30 × 7 mm fan on the side, right over the Pi's processor.

**When:** Instead of `shell.stl`, if you are fitting the fan or want to leave room for it.

**How to print:** Roof on the bed.

### Grille for the fan opening

<img src="img/fan_grille.png" alt="Grille for the fan opening" width="480">

**Files:** `stl/fan_grille.stl`

**What it is:** Closes the circle, the 4 holes and the wire slot, and lets the air through its slots. It pushes in from outside, without screws, its longer side up. It sticks out 1.6 mm.

**When:** If you printed `shell_fan.stl` and don't fit the fan.

**How to print:** Smooth face on the bed, no supports. If it goes in too hard, sand the ring's 8 small ribs; if it is loose, raise `fg_grip` in `fan_grille.scad`.

### DISPLAY push rod

<img src="img/push_rod.png" alt="DISPLAY push rod" width="480">

**Files:** `stl/push_rod.stl`

**What it is:** Goes through the wall and presses the Pico board's DISPLAY button.

**When:** Always.

**How to print:** Standing.

### Mounting ear

<img src="img/ear.png" alt="Mounting ear" width="480">

**Files:** `stl/ear.stl`

**What it is:** An L piece flush in a pocket of the front or the back with 2 M3 × 8 countersunk; its lug (4.3 mm hole) screws to the R2. Works with the box standing (4 ears in the pockets by the floor) or lying on the shell's side (4 in the pockets by that side).

**When:** Always: 5 (4 and 1 spare).

**How to print:** On edge, the L's profile on the bed: every layer holds the whole L, so it does not split at the bend.

### Ear blank

<img src="img/ear_blank.png" alt="Ear blank" width="480">

**Files:** `stl/ear_blank.stl`

**What it is:** The ear's plate without the lug: closes the 4 pockets you don't use flush, with its 2 screws.

**When:** Always: 4 (5 with the cradle).

**How to print:** Flat, visible face on the bed.

### Blanks for the unused connectors

<img src="img/blanks_all.png" alt="Blanks for the unused connectors" width="480">

**Files:** `stl/blanks/blank_US1.stl … blank_EXP.stl` · `stl/blanks/blanks_all.stl`

**What it is:** Looks only: one per sensor connector (US1–US5, VL1–VL4, EXP). It plugs onto the connector's pins like a Dupont and closes its strip of the opening flush; the connectors with a sensor stay open. To take it out, put a nail in the chamfer on one edge. If it falls out or goes in too hard, change `blank_pin_d` (1.3 mm; each hole has a lead-in chamfer) in `params.scad`.

**When:** Optional: those of the connectors you don't use (or `blanks_all.stl`, all ten).

**How to print:** Visible face on the bed, in the wall's colour.

## 3 · Back frame (pick one)

Closes the back window round the Pi's USB and Ethernet jacks. The Pi 4 and the Pi 5 have them the other way round, hence two frames.

### Frame for the Pi 4

<img src="img/frame_pi4.png" alt="Frame for the Pi 4" width="480">

**Files:** `stl/frame_pi4.stl`

**What it is:** Ethernet at the top, USB below.

**When:** If you fit a Raspberry Pi 4.

**How to print:** Outer face on the bed.

### Frame for the Pi 5

<img src="img/frame_pi5.png" alt="Frame for the Pi 5" width="480">

**Files:** `stl/frame_pi5.stl`

**What it is:** Ethernet at the bottom, USB above.

**When:** If you fit a Raspberry Pi 5.

**How to print:** Outer face on the bed.

## 4 · Cradle or tray for the R2 (optional)

Instead of the lower ears: it is screwed to the chassis and the box drops in standing. Or a tray with a velcro strap, no tabs. Pick one.

### Cradle

<img src="img/cradle.png" alt="Cradle" width="480">

**Files:** `stl/cradle.stl` · `stl/cradle_test.stl` · `stl/cradle_drill_template.stl`

**What it is:** A frame with three snap tabs that go into the lower ears' pockets, open in front of the meter. `cradle_test.stl` is one corner, to try the fit; `cradle_drill_template.stl` marks the 4 holes.

**When:** If you want to take the box out of the R2 without tools. Print the test corner first.

**How to print:** Floor on the bed. When done, cut the thin ties under each tab.

### Flat tray

<img src="img/tray_flat.png" alt="Flat tray" width="480">

**Files:** `stl/tray_flat.stl` · `stl/tray_flat_drill_template.stl`

**What it is:** A tray without tabs, screwed right on the chassis: 1 mm free per side, walls only at the 4 corners and slots for a 20 mm velcro strap over the roof. The box goes in either way round, without ears.

**When:** If you want to put the box in and out without forcing anything. 4 M3 × 8 into inserts in the chassis.

**How to print:** As it is, floor on the bed, no supports.

### Raised tray

<img src="img/tray_raised.png" alt="Raised tray" width="480">

**Files:** `stl/tray_raised.stl` · `stl/tray_raised_drill_template.stl`

**What it is:** As the flat one, but on a foot: 40 mm over the R2's floor, overhanging 25 mm to keep the box off the wall. It leaves 3 mm per side for foam strips.

**When:** If something is in the way at the bottom or the box sits against a wall. 4 M3 × 12 into inserts in the chassis.

**How to print:** Standing, as it is, no supports.

## 5 · HDMI on the back (optional)

The base already has the HDMI window and two M3 inserts. Depending on what goes there:

### HDMI holder for an FPC kit

<img src="img/hdmi_holder.png" alt="HDMI holder for an FPC kit" width="480">

**Files:** `stl/hdmi_holder.stl`

**What it is:** A hood holding the "A Female" board of an FPV FPC HDMI kit: 90° micro-HDMI plug, flat ribbon and HDMI A female board. The ribbon goes in through the window and under the Pi to its HDMI 0.

**When:** You use the FPC HDMI kit. Measure the A Female board before printing (`fpc_a` in `hdmi_fpc.scad`).

**How to print:** Outer face on the bed, hood up. 2 × M3 × 8 countersunk.

### Blank HDMI cover

<img src="img/hdmi_cover.png" alt="Blank HDMI cover" width="480">

**Files:** `stl/hdmi_cover.stl`

**What it is:** Closes the HDMI window with a plug that fills it.

**When:** No HDMI fitted.

**How to print:** Outer face on the bed. 2 × M3 × 8 countersunk.

With a **panel HDMI female jack with a flange and 2 M3 screws** nothing needs printing: it screws straight onto the base's inserts.

## Files not to print on their own

| File | What it is for |
|---|---|
| `wall.stl`, `logo_navy.stl`, `logo_blue.stl`, `logo_grey.stl` | The 4 bodies inside `wall_multicolor*.3mf`. Use them only to build your own multicolour project in a slicer that can't read the 3MF. |
| `leds/wall_led.stl`, `leds/logo_*_led.stl` | The same for `wall_led_multicolor*.3mf`. |
| `leds/led_lenses_inlaid.stl` | The lenses inside `wall_led_lenses_multicolor*.3mf`. |
| `leds/wall_led_cone.stl` | The same for `wall_led_cone_multicolor*.3mf` (with the same `logo_*_led.stl`). |
