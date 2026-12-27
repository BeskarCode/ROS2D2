// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// v4: two places in the base for the Adafruit BNO085 IMU (product 4754), under the Pi's back half, behind
// the straight plugs. The IMU must lie level with the box as it is mounted:
//   floor: flat on the floor, for the box STANDING
//   wall:  on the divider's Pi-side face, for the box LYING on the shell's side
// Only one is used at a time; neither's bosses get in the way of the other's board. The board's 4 M2.5
// screws bite into the bosses (2.2 holes). Its wires go to the Pi (UART), the box unchanged otherwise.

imu_board = [25.4, 22.86];           // Adafruit 4754 (Adafruit-BNO08x-PCB .brd)
imu_holes = [20.32, 17.78];          // between hole centres, along its long and short sides
imu_boss_d = 5;  imu_boss_h = 5;     // the board stands this far off: its chip and STEMMA plugs, the solder
imu_parts = 3;                       // each face of the board: parts or solder (for the ghosts)
imu_y = [52, 79.4];                  // both: behind the straight plugs' ribbon (y 47), before the shell's bosses (y 81)

// floor: the long side along Y, the short along X, beside the wall place's bosses
function imu_floor_c() = [div_x[1] + imu_boss_h + 0.5 + imu_board[1] / 2, (imu_y[0] + imu_y[1]) / 2, wall];
// wall: the long side along Y, the short along Z, over the floor place's bosses and under the Pi
function imu_wall_c() = [div_x[1], (imu_y[0] + imu_y[1]) / 2, wall + imu_boss_h + 0.5 + imu_board[1] / 2];

module imu_pattern() for (i = [-1, 1], j = [-1, 1]) translate([i * imu_holes[0] / 2, j * imu_holes[1] / 2, 0]) children();

// boss axes, in each place's frame: z out of the surface
module at_imu_floor() translate(imu_floor_c()) rotate([0, 0, 90]) children();                 // long side along Y
module at_imu_wall() translate(imu_wall_c()) rotate([0, 90, 0]) rotate([0, 0, -90]) children(); // z -> +X, long side along Y

module imu_floor_bosses() at_imu_floor() imu_pattern() translate([0, 0, -0.01]) cylinder(d = imu_boss_d, h = imu_boss_h + 0.01, $fn = 24);
module imu_wall_bosses() at_imu_wall() imu_pattern() translate([0, 0, -0.01]) cylinder(d = imu_boss_d, h = imu_boss_h + 0.01, $fn = 24);
module imu_boss_holes() {
    at_imu_floor() imu_pattern() translate([0, 0, 0.5]) cylinder(d = m25_hole, h = imu_boss_h + 1, $fn = 20);
    at_imu_wall() imu_pattern() translate([0, 0, -1]) cylinder(d = m25_hole, h = imu_boss_h + 2, $fn = 20);
}
// for the check: the holes' axes, a little thinner than the holes (nothing of the base inside them)
module imu_boss_hole_axes() {
    at_imu_floor() imu_pattern() translate([0, 0, 1]) cylinder(d = m25_hole - 0.2, h = imu_boss_h, $fn = 20);
    at_imu_wall() imu_pattern() translate([0, 0, 0.5]) cylinder(d = m25_hole - 0.2, h = imu_boss_h, $fn = 20);
}

// the board in each place, with its parts and solder on both faces
module ghost_imu_floor() at_imu_floor() translate([-imu_board[0] / 2, -imu_board[1] / 2, imu_boss_h - imu_parts])
    cube([imu_board[0], imu_board[1], pcb_t + 2 * imu_parts]);
module ghost_imu_wall() at_imu_wall() translate([-imu_board[0] / 2, -imu_board[1] / 2, imu_boss_h - imu_parts])
    cube([imu_board[0], imu_board[1], pcb_t + 2 * imu_parts]);
