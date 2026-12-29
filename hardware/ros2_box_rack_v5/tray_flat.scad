// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The flat tray: the raised tray (tray_raised.scad) without the pedestal nor the overhang, right on the droid's
// chassis. No tabs: flat_play free per side, walls only at the 4 corners, the box either way round; what holds it is a
// 20 mm velcro strap over the roof (two slots front and back, as in the raised one), under each slot's outer bar.
// 4 M3 x 8 from above into inserts in the chassis, under the box (box out), their heads sunk in the floor.
// Prints as it stands, no supports: the only bridges are the 4 bars (22 mm). Same frame as the box: its floor at z = 0.
include <params.scad>
include <tray_raised.scad>

flat_play = 1;                           // free per side round the box
flat_floor = 7;                          // under the box
flat_screw_m = [5, 8];                   // the screws, in from the box's corners (x, y)
flat_seat = 3;                           // floor left under the screw heads: M3 x 8 goes 5 mm into the chassis
flat_bore_d = 7;
flat_win = [14, 18, W - 14, D - 18];     // open middle
flat_lug_out = 10;                       // slot (tray_slot) + outer bar
flat_under = 3.2;                        // room for the strap under the outer bar

function flat_screws() = let(m = flat_screw_m) [for (x = [m[0], W - m[0]], y = [m[1], D - m[1]]) [x, y]];
function flat_slot_x(s) = W / 2 + s * (tray_slot[0] / 2 + 2) - tray_slot[0] / 2;

module _flat_outline() let(o = tray_out(flat_play), l = flat_lug_out) {
    translate([o[0], o[1]]) square([o[2] - o[0], o[3] - o[1]]);
    translate([tray_lug_x[0], o[1] - l]) square([tray_lug_x[1] - tray_lug_x[0], o[3] - o[1] + 2 * l]);
}
module _flat_window() let(w = flat_win) translate([w[0], w[1]]) square([w[2] - w[0], w[3] - w[1]]);
module _flat_strap_cuts() let(o = tray_out(flat_play), y = o[1] - tray_slot_y - tray_slot[1]) for (s = [-1, 1]) {   // the front ones
    translate([flat_slot_x(s), y, -flat_floor - 1]) cube([tray_slot[0], tray_slot[1], flat_floor + 2]);     // slot
    translate([flat_slot_x(s), o[1] - flat_lug_out - 1, -flat_floor - 1]) cube([tray_slot[0], flat_lug_out + 1 - tray_slot_y - 0.01, flat_under + 1]);
}
module flat_screw_holes(d = m3_clear) for (p = flat_screws()) translate([p[0], p[1], -flat_floor - 1]) cylinder(d = d, h = flat_floor + 2, $fn = 24);

module tray_flat() {
    difference() {
        translate([0, 0, -flat_floor]) linear_extrude(flat_floor) difference() { _flat_outline(); _flat_window(); }
        _both_ends() _flat_strap_cuts();
        flat_screw_holes();
        for (p = flat_screws()) translate([p[0], p[1], -flat_floor + flat_seat]) cylinder(d = flat_bore_d, h = flat_floor, $fn = 32);
    }
    _tray_walls(flat_play);
}
module print_tray_flat() translate([0, 0, flat_floor]) tray_flat();

module tray_flat_template() linear_extrude(1.2) difference() {
    _flat_outline();
    _flat_window();
    for (p = flat_screws()) translate(p) circle(d = 2, $fn = 24);
}

// --- for the checks ---
module flat_heads() for (p = flat_screws()) translate([p[0], p[1], -flat_floor + flat_seat + 0.01]) cylinder(d = 6, h = 3, $fn = 24);   // up to a cap head
module flat_driver_zone() for (p = flat_screws()) translate([p[0], p[1], -flat_floor + flat_seat + 0.1]) cylinder(d = 6.5, h = 90, $fn = 24);
module flat_strap_zone() _both_ends() for (s = [-1, 1]) let(o = tray_out(flat_play), x = flat_slot_x(s) + 1, y = o[1] - tray_slot_y - tray_slot[1]) {
    translate([x, y + 0.5, -flat_floor + 0.05]) cube([20, 3, flat_floor + 5]);                              // down the slot
    translate([x, o[1] - flat_lug_out - 5, -flat_floor + 0.05]) cube([20, 13, 3]);                          // and out under the bar
}
