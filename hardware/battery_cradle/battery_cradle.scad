// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Battery cradle: a frame screwed to the droid's chassis (M3 screws from above, through its end bosses, into heat-set
// inserts in the chassis; nothing sticks out past the long sides); the battery drops in lying,
// held by the walls alone; its cables leave from the top.
//     openscad -D 'part="battery_cradle"' -o battery_cradle.stl battery_cradle.scad
include <params.scad>

part = "battery_cradle";

function bat_in() = [-bat_gap, -bat_gap, bat[0] + bat_gap, bat[1] + bat_gap];
function bat_out() = let(i = bat_in()) [i[0] - bat_t, i[1] - bat_t, i[2] + bat_t, i[3] + bat_t];
function bat_screws() = let(o = bat_out(), e = bat_boss_off, r = bat_boss_d / 2)
    [for (x = [o[0] - e, o[2] + e], y = [o[1] + r, o[3] - r]) [x, y]];
function bat_boss_top() = bat_boss_h - bat_floor_t;

module _rect(r, z0, z1) translate([r[0], r[1], z0]) cube([r[2] - r[0], r[3] - r[1], z1 - z0]);
module bat_screw_holes() for (p = bat_screws())
    translate([p[0], p[1], -bat_floor_t - 1]) cylinder(d = m3_clear, h = bat_boss_h + 2, $fn = 24);
// the finger notches: in both long walls, centred, down to bat_notch_z, round bottom
module bat_notches() for (y = [bat_out()[1] - 1, bat_in()[3] - 1]) {
    w = bat_notch_w;  r = w / 2;
    translate([bat[0] / 2, y, 0]) hull() {
        translate([0, 0, bat_notch_z + r]) rotate([-90, 0, 0]) cylinder(r = r, h = bat_t + bat_gap + 2, $fn = 48);
        translate([-r, 0, bat_h]) cube([w, bat_t + bat_gap + 2, 1]);
    }
}

module bat_cradle() {
    i = bat_in();  o = bat_out();  c = bat_chamfer;
    difference() {
        union() {
            _rect(o, -bat_floor_t, bat_h);
            for (p = bat_screws()) hull() {                                  // joined to the end wall, inside the width
                translate([p[0], p[1], -bat_floor_t]) cylinder(d = bat_boss_d, h = bat_boss_h, $fn = 40);
                translate([p[0] < 0 ? o[0] : o[2] - bat_t, p[1] - bat_boss_d / 2, -bat_floor_t]) cube([bat_t, bat_boss_d, bat_boss_h]);
            }
        }
        _rect(i, 0, bat_h + 1);                                              // the battery's room
        _rect([bat_ledge, bat_ledge, bat[0] - bat_ledge, bat[1] - bat_ledge], -bat_floor_t - 1, 1);   // open middle
        hull() {                                                             // lead-in
            _rect(i, bat_h - c, bat_h - c + 0.01);
            _rect([i[0] - c, i[1] - c, i[2] + c, i[3] + c], bat_h + 0.01, bat_h + 0.02);
        }
        for (x = [i[0], i[2]], y = [i[1], i[3]]) translate([x, y, 0]) cylinder(r = bat_corner_r, h = bat_h + 1, $fn = 24);
        bat_notches();
        bat_screw_holes();
    }
}
module print_bat_cradle() translate([0, 0, bat_floor_t]) bat_cradle();

// test ring: the whole outline, bat_ring_h high (both 60 and 130 between real opposite walls), to tune bat_gap first
module bat_test_box() intersection() { bat_cradle(); translate([-50, -50, -bat_floor_t - 1]) cube([bat[0] + 100, bat[1] + 100, bat_floor_t + 1 + bat_ring_h]); }
module print_bat_test() translate([0, 0, bat_floor_t]) bat_test_box();
// drill template: on the chassis where the cradle goes, mark the 4 centres (2 mm pilot), drill them for the inserts
bat_template_t = 1.2;
function bat_template_holes() = bat_screws();
bat_template_pilot = 2;
module bat_drill_template() linear_extrude(bat_template_t) difference() {
    o = bat_out();
    hull() {
        translate([o[0], o[1]]) square([o[2] - o[0], o[3] - o[1]]);
        for (p = bat_screws()) translate(p) circle(d = bat_boss_d, $fn = 40);
    }
    for (p = bat_template_holes()) translate(p) circle(d = bat_template_pilot, $fn = 24);
    translate([12, 10]) square([bat[0] - 24, bat[1] - 20]);
}

module dot() cube(0.01);
module battery() cube([bat[0], bat[1], bat_h + 1]);
// at the notch's lowest point (its bottom is round), across the wall: nothing over it, the wall under it
module notch_zone(z0, z1) for (y = [bat_out()[1], bat_in()[3]])
    translate([bat[0] / 2 - 0.5, y + 0.05, z0]) cube([1, bat_t + bat_gap - 0.1, z1 - z0]);

if (part == "battery_cradle") print_bat_cradle();
else if (part == "echo_bat") {
    echo("bat", bat); echo("bat_h", bat_h); echo("bat_gap", bat_gap); echo("bat_t", bat_t);
    echo("bat_screws", bat_screws()); echo("bat_out", bat_out()); echo("bat_ring_h", bat_ring_h); echo("bat_floor_t", bat_floor_t);
    dot();
}
else if (part == "battery_cradle_test") print_bat_test();
else if (part == "battery_cradle_drill_template") bat_drill_template();
else if (part == "check_bat_vs_battery") intersection() { bat_cradle(); battery(); }
else if (part == "check_bat_ledge") intersection() { bat_cradle(); translate([0, 0, -1]) cube([bat[0], bat[1], 1]); }
else if (part == "check_bat_screw_through") intersection() {          // the screw goes right through
    bat_cradle();
    for (p = bat_screws()) translate([p[0], p[1], -bat_floor_t - 1]) cylinder(d = m3_clear - 0.2, h = bat_boss_h + 2, $fn = 24);
}
else if (part == "check_bat_template_holes") intersection() {           // a pin in every centre finds a hole
    bat_drill_template();
    for (p = bat_screws()) translate([p[0], p[1], -1]) cylinder(d = bat_template_pilot - 0.4, h = 5, $fn = 16);
}
else if (part == "check_bat_notch_low") intersection() { bat_cradle(); notch_zone(bat_notch_z + 0.05, bat_h + 1); }
else if (part == "check_bat_notch_keeps") intersection() { bat_cradle(); notch_zone(0, bat_notch_z - 0.05); }
else assert(false, str("unknown part ", part));
