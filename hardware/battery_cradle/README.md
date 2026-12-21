# Battery cradle

A cradle screwed to the R2's chassis: the battery (60 × 130 mm, lying flat) drops in and the walls alone hold it, no
screws to put it in or take it out. Its cables leave from the top. Same idea as the ROS2D2 box's cradle
(`../ros2_box_rack_v4`, `cradle.stl`).

![](img/battery_cradle.png)

## Parts (in `stl/`, already in print orientation, PLA+, no supports)

| File | What it is |
|---|---|
| `battery_cradle.stl` | The cradle: 15 mm frame, ledge with an open middle, 2 finger notches |
| `battery_cradle_test.stl` | Test piece: one corner of the cradle, to check the fit first |
| `battery_cradle_drill_template.stl` | Template to mark the 4 holes on the chassis |

## Assembly

1. Print `battery_cradle_test.stl` first and try it on a corner of the battery. It should go in snug, without forcing.
   If it is too hard or too loose, change `bat_gap` in `params.scad` (0.15 mm per side) and rebuild with
   `python -I hardware/battery_cradle/build.py`.
2. Lay `battery_cradle_drill_template.stl` on the chassis where the cradle goes, mark the 4 holes and drill them 3.4 mm.
3. Set 4 M3 heat-set inserts (4.0 mm hole, 6 deep) from the face that sits on the chassis, half a millimetre under it
   (proud inserts make the cradle rock).
4. Screw the cradle from below with 4 M3 screws as long as the chassis is thick + 5 mm.
5. Drop the battery in, cables up. To take it out, grab it by the notches.

Measurements in `params.scad`; the tests (`python -m pytest hardware/battery_cradle/tests`) check that the battery goes
in without touching the frame, that the inserts stay outside and closed and that the notches leave a wall under them.
