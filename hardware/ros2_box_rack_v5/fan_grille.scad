// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The fan's opening closed without reprinting the shell: a grille that pushes in from outside. Its plate covers the
// circle, the 4 screw holes and the wire slot; a ring grips the circle with 8 small crush ribs and 4 pins go in the
// screw holes. The slats follow the shell's own slots.
// Print frame: the outside face on the bed (z = 0), ring and pins up. +y is up on the box, +x is towards its front.
include <params.scad>

fg_t = 1.6;                                   // plate
fg_half = 16.4;  fg_top = 19;                 // half its width (the next slot of the shell starts at 17), and up: past the wire slot (17)
fg_ring_d = fan_open_d - 0.4;  fg_ring_wall = 1.6;
fg_grip = 0.25;                               // the crush ribs stand this much past the opening, per side
fg_pin_d = fan_hole_d - 0.4;
fg_in = wall + 0.8;                           // how deep the ring and the pins go: the wall, and a little past it
fg_slot = 2;  fg_pitch = 4.5;                 // slot_w and slot_pitch of the shell
fg_rib = 2.4;                                 // the rib across the middle that ties the slats

module fg_plate() {
    hull() for (z = [0, 0.6]) translate([0, 0, z]) linear_extrude(z == 0 ? 0.01 : fg_t - 0.6) offset(delta = z == 0 ? -0.6 : 0)
        offset(r = 2, $fn = 32) translate([-fg_half + 2, -fg_half + 2]) square([2 * fg_half - 4, fg_half + fg_top - 4]);
}
// the slots, on the same grid as the shell's (they start at y = 24 there), inside the ring
module fg_slots() {
    r = fg_ring_d / 2 - fg_ring_wall;
    intersection() {
        translate([0, 0, -1]) cylinder(r = r, h = fg_t + 2, $fn = 96);
        for (i = [0 : 12]) let(y = 24 + i * fg_pitch) if (abs(fan_c()[0] - y - fg_slot / 2) < r - 1.5) for (s = [-1, 1])      // no slivers at the sides
            translate([fan_c()[0] - y - fg_slot, s > 0 ? fg_rib / 2 : -r - fg_rib / 2, -1]) cube([fg_slot, r, fg_t + 2]);
    }
}
module fan_grille(grip = true) {
    difference() { fg_plate(); fg_slots(); }
    translate([0, 0, fg_t - 0.01]) {
        difference() {
            union() {
                cylinder(d = fg_ring_d, h = fg_in - 0.6, $fn = 96);
                translate([0, 0, fg_in - 0.61]) cylinder(d1 = fg_ring_d, d2 = fg_ring_d - 1, h = 0.61, $fn = 96);      // lead-in
                if (grip) for (a = [22.5 : 45 : 359]) rotate(a) hull() {                                                // never on the wire slot (90)
                    translate([fan_open_d / 2 + fg_grip - 0.5, 0, 0]) cylinder(r = 0.5, h = wall - 0.8, $fn = 16);
                    translate([fg_ring_d / 2 - 0.6, 0, 0]) cylinder(r = 0.5, h = fg_in - 0.6, $fn = 16);
                }
            }
            translate([0, 0, -1]) cylinder(d = fg_ring_d - 2 * fg_ring_wall, h = fg_in + 2, $fn = 96);
        }
        for (sx = [-1, 1], sy = [-1, 1]) translate([sx, sy, 0] * fan_pitch / 2) {
            cylinder(d = fg_pin_d, h = fg_in - 0.6, $fn = 32);
            translate([0, 0, fg_in - 0.61]) cylinder(d1 = fg_pin_d, d2 = fg_pin_d - 1, h = 0.61, $fn = 32);
        }
    }
}
// on the box: pushed in from outside, its plate on the right side (x = W)
module fan_grille_placed(grip = true) let(c = fan_c())
    translate([W + fg_t, c[0], c[1]]) multmatrix([[0, 0, -1, 0], [-1, 0, 0, 0], [0, 1, 0, 0]]) fan_grille(grip);
