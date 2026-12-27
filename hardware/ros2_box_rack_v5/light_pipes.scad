// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Light pipes: the Pico board's 10 LEDs and the Pico's own seen from outside the main face. The LED face (wall_led) prints
// a dark tube from each hole to just over its LED, so the light is not lost on the way; outside, a thin
// translucent lens presses into a recess at the mouth of each tube, flush with the face. Cone version
// ($lp_cone): the recess floor is a 45 deg cone down to the bore and the lens matches it.
include <params.scad>

function led_world(i) = pico2world(pico_leds[i][1], pico_leds[i][2]) - [led_base(pico_leds[i]), 0, 0];
function lp_tip_x() = pico_x() - led_h - led_air;       // where a tube ends, over its LED
function lp_narrow_x() = pico_x() - oled_thick - 0.5;   // from here on the tube is thinner: the board's low parts

// --- the LED face: tubes, bores and lens recesses -------------------------------------------------
module lp_at(i) { w = led_world(i); translate([0, w[1], w[2]]) rotate([0, 90, 0]) children(); }   // +Z -> +X

module lp_tubes() {
    for (i = [0 : len(pico_leds) - 1]) if (led_tube(pico_leds[i])) lp_at(i) {
        translate([0, 0, wall - 0.01]) cylinder(d = lp_tube_od, h = lp_narrow_x() - wall + 0.01, $fn = 40);
        translate([0, 0, lp_narrow_x() - 0.01]) cylinder(d = lp_tip_od, h = lp_tip_x() - lp_narrow_x() + 0.01, $fn = 32);
    }
}

// extra: grows every cut (clearance checks)
module lp_holes(extra = 0) {
    for (i = [0 : len(pico_leds) - 1]) lp_at(i) {
        if (led_tube(pico_leds[i])) {
            translate([0, 0, -1]) cylinder(d = lp_bore + extra, h = lp_narrow_x() + 1.01, $fn = 32);
            translate([0, 0, lp_narrow_x()]) cylinder(d = lp_tip_bore + extra, h = lp_tip_x() - lp_narrow_x() + 1, $fn = 32);
        } else translate([0, 0, -1]) cylinder(d = lp_bore + extra, h = wall + 2, $fn = 32);   // straight through the face
        translate([0, 0, -1]) cylinder(d = lp_hole + extra, h = lp_lens_t + 1.05, $fn = 48);  // the lens recess, 0.05 deeper
        if ($lp_cone) translate([0, 0, lp_lens_t + 0.05 - 0.01])                              // its floor: a 45 deg cone to the bore
            cylinder(d1 = lp_hole + extra, d2 = lp_bore + extra - 0.02, h = (lp_hole - lp_bore) / 2 + 0.01, $fn = 48);
        translate([0, 0, -0.01]) cylinder(d1 = lp_hole + 2 * lp_chamfer + 0.02 + extra, d2 = lp_hole + extra, h = lp_chamfer + 0.01, $fn = 48);
    }
}

// lenses printed with the face (AMS): they fill the recesses of wall_led, flush, 4 layers; the bore stays open behind
module led_lenses_inlaid() intersection() { lp_holes(); cube([lp_lens_t + 0.05, D, H]); }

// --- the lenses (translucent): a thin disc flush with the face and a stem pressed into the tube ----------
// its rim carries the mouth's 45 deg chamfer all round, lp_lens_fit off it: the lens fills the chamfer, nothing loose
module lente_rim() cylinder(d1 = lp_hole + 2 * lp_chamfer - 2 * lp_lens_fit, d2 = lp_lens_d, h = lp_chamfer, $fn = 48);
module lente() {
    lente_rim();
    cylinder(d = lp_lens_d, h = lp_lens_t, $fn = 48);
    cylinder(d = lp_stem_d, h = lp_lens_t + lp_stem_l, $fn = 32);
}
// cone version: the disc grows into a cone that sits on the recess cone (self-centring) and narrows to the stem
lc_z = lp_lens_t + 0.05 + (lp_hole - lp_cone_fit - lp_lens_d) / 2;     // where the lens cone starts (its d = lp_lens_d)
module lente_cono() {
    lente_rim();
    cylinder(d = lp_lens_d, h = lc_z, $fn = 48);
    translate([0, 0, lc_z - 0.01]) cylinder(d1 = lp_lens_d, d2 = lp_stem_d, h = (lp_lens_d - lp_stem_d) / 2 + 0.01, $fn = 48);
    cylinder(d = lp_stem_d, h = lp_lens_t + lp_stem_l, $fn = 32);
}
module lentes_montadas() { for (i = [0 : len(pico_leds) - 1]) lp_at(i) if ($lp_cone) lente_cono(); else lente(); }
// to print: discs on the bed (the face that shows comes out smooth), 11 + 2 spares
module led_lenses() { for (k = [0 : lp_lens_n - 1]) translate([(k % 4) * 9, floor(k / 4) * 9, 0]) if ($lp_cone) lente_cono(); else lente(); }
