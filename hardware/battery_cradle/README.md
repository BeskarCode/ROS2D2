# Battery cradle

A cradle screwed to the R2's chassis: the battery (60 × 130 mm, lying flat) drops in and the walls alone hold it, no
screws to put it in or take it out. Its cables leave from the top. Same idea as the ROS2D2 box's cradle
(`../ros2_box_rack_v4`, `cradle.stl`).

![](img/battery_cradle.png)

## Parts (in `stl/`, already in print orientation, PLA+, no supports)

| File | What it is |
|---|---|
| `battery_cradle.stl` | The cradle: 15 mm frame, ledge with an open middle, 2 finger notches, 4 bosses with through holes only past the ends (nothing sticks out past the long sides) |
| `battery_cradle_test.stl` | Test ring: the cradle's whole outline, 5 mm high, to check the fit first |
| `battery_cradle_drill_template.stl` | Template to mark the 4 holes on the chassis |

## Assembly

1. Print `battery_cradle_test.stl` first and put the battery in the ring. It should drop in without forcing and without
   rattling. If it is too hard or too loose, change `bat_gap` in `params.scad` (0.3 mm per side) and rebuild with
   `python -I hardware/battery_cradle/build.py`.
2. Lay `battery_cradle_drill_template.stl` on the chassis where the cradle goes and mark the 4 centres through its 2 mm
   holes. Drill the chassis for 4 M3 heat-set inserts (4.0 mm hole, about 6 deep) and set them flush.
3. Screw the cradle down from above with 4 M3 × 12 screws through the bosses' through holes (7 mm of boss + 5 mm in
   the insert; at most chassis + 5 mm if the chassis is thin).
4. Drop the battery in, cables up. To take it out, grab it by the notches.

Measurements in `params.scad`; the tests (`python -m pytest hardware/battery_cradle/tests`) check that the battery goes
in without touching the frame, that the screw holes go through and stay past the ends only and that the notches leave a wall under them.
