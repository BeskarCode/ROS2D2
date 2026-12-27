// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The cradle: a base screwed to the droid's chassis; the box drops in standing and stays there.
// In the box's frame: the box fills [0, W] x [0, D] from z = 0 (its floor) up. The cradle's walls stand round it
// (cradle_gap of play, cradle_t thick) from the chassis (z = -cradle_floor_t) to cradle_h; a ledge under the box's
// edge, open in the middle; press ribs on the walls; 4 bosses past the front and the back (nothing past the sides) with
// through holes: M3 screws from above into heat-set inserts in the chassis.
include <params.scad>
include <ears.scad>

function cradle_in() = [-cradle_gap, -cradle_gap, W + cradle_gap, D + cradle_gap];          // inner outline (x0, y0, x1, y1)
function cradle_out() = let(i = cradle_in(), t = cradle_t) [i[0] - t, i[1] - t, i[2] + t, i[3] + t];
// front: by both corners; back: the left one moves right, past the back tab's slot (its lip would be in the way)
function cradle_screws() = let(o = cradle_out(), e = cradle_boss_off, r = cradle_boss_d / 2,
                               xb = ear_sites[4][2] + ear_plate[1] - cradle_tab_m + cradle_tab_slot + r + 0.7)
    [[o[0] + r, o[1] - e], [o[2] - r, o[1] - e], [xb, o[3] + e], [o[2] - r, o[3] + e]];
function cradle_boss_top() = cradle_boss_h - cradle_floor_t;

// the box's screws from under its floor (the main face's tabs, countersunk): keep the ledge off them
function box_floor_screws() = [for (y = wall_tab_y) [wall + 5, y]];

module _rect(r, z0, z1) translate([r[0], r[1], z0]) cube([r[2] - r[0], r[3] - r[1], z1 - z0]);

// a rib on wall w at position p (along it): from the wall's inner face it reaches cradle_rib_in into the box,
// full depth low down and fading to the wall over its top 3 mm (lead-in)
// the back drops to cradle_back_h under the Pi's frame (its flange and lower screw come down to z 21.75)
function cradle_back_low_x() = let(w = marco_win()) [w[0] - marco_lip - cradle_back_m, w[2] + marco_lip + cradle_back_m];
function cradle_wall_top(w, p) = let(b = cradle_back_low_x()) w == "back" && p > b[0] && p < b[1] ? cradle_back_h : cradle_h;
function cradle_back_plug_gap() = min([for (q = concat(pi4_ports, pi5_ports)) pi_z0() + q[1] - port_half(q[0]) - cradle_plug_m]) - cradle_back_h;
module cradle_back_low() {
    b = cradle_back_low_x();  c = cradle_chamfer;  y = D + cradle_gap;
    translate([b[0], y - 0.01, cradle_back_h]) cube([b[1] - b[0], cradle_t + 1, cradle_h]);
    hull() {                                                             // lead-in at the low top too
        translate([b[0], y, cradle_back_h - c]) cube([b[1] - b[0], 0.01, 0.01]);
        translate([b[0], y + c, cradle_back_h]) cube([b[1] - b[0], 0.01, 0.01]);
        translate([b[0], y - 0.01, cradle_back_h]) cube([b[1] - b[0], 0.01, 0.01]);
    }
}
module _rib(w, p) {
    reach = cradle_gap + cradle_rib_in;  z0 = cradle_chamfer + 1;  z1 = cradle_wall_top(w, p) - cradle_chamfer - 0.5;
    // in the wall's frame: u along the wall, v into the box from the wall's inner face, z up
    m = w == "front" ? [[1, 0, 0, 0], [0, 1, 0, -cradle_gap], [0, 0, 1, 0]]
      : w == "back"  ? [[-1, 0, 0, 0], [0, -1, 0, D + cradle_gap], [0, 0, 1, 0]]
      : w == "left"  ? [[0, 1, 0, -cradle_gap], [1, 0, 0, 0], [0, 0, 1, 0]]
      :                [[0, -1, 0, W + cradle_gap], [1, 0, 0, 0], [0, 0, 1, 0]];
    u = w == "back" ? -p : p;
    multmatrix(concat(m, [[0, 0, 0, 1]])) hull() {
        translate([u - cradle_rib_w / 2, -0.01, z0]) cube([cradle_rib_w, reach + 0.01, z1 - 3 - z0]);
        translate([u - cradle_rib_w / 2, -0.01, z1 - 0.01]) cube([cradle_rib_w, 0.02, 0.01]);
    }
}
module cradle_ribs() for (r = cradle_ribs) _rib(r[0], r[1]);

module _walls() {
    i = cradle_in();  o = cradle_out();  c = cradle_chamfer;
    difference() {
        union() {
            _rect(o, -cradle_floor_t, cradle_h);
            cradle_bosses();
        }
        _rect(i, 0, cradle_h + 1);                                       // the box's room
        _rect([cradle_ledge, cradle_ledge, W - cradle_ledge, D - cradle_ledge], -cradle_floor_t - 1, 1);   // open middle
        hull() {                                                         // lead-in chamfer
            _rect(i, cradle_h - c, cradle_h - c + 0.01);
            _rect([i[0] - c, i[1] - c, i[2] + c, i[3] + c], cradle_h + 0.01, cradle_h + 0.02);
        }
        for (x = [i[0], i[2]], y = [i[1], i[3]]) translate([x, y, 0]) cylinder(r = cradle_corner_r, h = cradle_h + 1, $fn = 24);   // corner relief
        for (s = box_floor_screws()) translate([s[0], s[1], -cradle_floor_t - 1]) cylinder(d = m3_head_d + 1, h = cradle_floor_t + 2, $fn = 32);
        cradle_screw_holes();
    }
}
// the left wall is open in front of the battery meter: it shows, its buttons are at hand, the box still drops in
module cradle_meter_gap() let(h = meter_bezel[0] / 2 + cradle_meter_m)
    translate([-cradle_gap - cradle_t - 1, meter_c[0] - h, cradle_meter_z]) cube([cradle_t + 1.01, 2 * h, cradle_h]);
module cradle_bosses() let(o = cradle_out()) for (p = cradle_screws()) hull() {   // joined to the front / back wall
    translate([p[0], p[1], -cradle_floor_t]) cylinder(d = cradle_boss_d, h = cradle_boss_h, $fn = 40);
    translate([p[0] - cradle_boss_d / 2, p[1] < 0 ? o[1] : o[3] - cradle_t, -cradle_floor_t]) cube([cradle_boss_d, cradle_t, cradle_boss_h]);
}
module cradle_screw_holes() for (p = cradle_screws())
    translate([p[0], p[1], -cradle_floor_t - 1]) cylinder(d = m3_clear, h = cradle_boss_h + 2, $fn = 24);

// --- snap tabs: over the lower ("vertical") ear sites; the back one by the Pi (x 20.5) is skipped, the back
// wall drops there for the Pi's frame (task 3) and that pocket keeps its blank ---
cradle_tab_sites = [for (s = ear_sites) if (s[1] == "vertical" && !(s[0] == "back" && s[2] + ear_plate[1] > cradle_back_low_x()[0])) s];
function cradle_tab_z() = [0.5, cradle_h - cradle_tab_top];                                 // free end, root
function cradle_tooth_z() = let(z0 = ear_e - ear_fit + 0.5) [z0, z0 + cradle_tooth_h];
// worst case: the box's edge on the top of the tooth's vertical face, the tab bent cradle_tooth out
function cradle_tab_lever() = cradle_tab_z()[1] - (cradle_tooth_z()[1] - cradle_tooth - cradle_gap);
function cradle_tab_strain() = let(L = cradle_tab_lever()) 1.5 * cradle_tab_t * cradle_tooth / (L * L);
function cradle_tooth_rise() = (cradle_tooth + cradle_gap) * tan(cradle_tooth_release);
// in the front's frame (back = mirrored in y): the tab's span along x
function _tab_x(s) = [s[2] + cradle_tab_m, s[2] + ear_plate[1] - cradle_tab_m];
module _at_face(s) if (s[0] == "front") children(); else translate([0, D, 0]) mirror([0, 1, 0]) children();
module _tab_slots(s) _at_face(s) {                 // what is cut out of the wall round the tab
    x = _tab_x(s);  z = cradle_tab_z();  g = cradle_gap;
    translate([x[0] - cradle_tab_slot, -g - cradle_t - 1, 0]) cube([x[1] - x[0] + 2 * cradle_tab_slot, cradle_t + 1.01, z[1]]);
}
module _tab_body(s) _at_face(s) {
    x = _tab_x(s);  z = cradle_tab_z();  g = cradle_gap;
    translate([x[0], -g - cradle_tab_t, z[0]]) cube([x[1] - x[0], cradle_tab_t + 0.01, z[1] - z[0] + 0.01]);
    y0 = -g - cradle_tab_t + 0.01;  p = cradle_pull;                    // finger lip, 45 deg underside (no overhang)
    translate([x[0], 0, 0]) rotate([90, 0, 90]) linear_extrude(x[1] - x[0])
        polygon([[y0, z[0]], [y0, z[0] + p + 2], [y0 - p, z[0] + p + 2], [y0 - p, z[0] + p]]);
    for (xt = _tie_x(s)) translate([xt, -g - cradle_tab_t, -0.01]) cube([cradle_tie_w, cradle_tab_t, z[0] + 0.02]);   // ties
}
function _tie_x(s) = let(x = _tab_x(s)) [x[0], x[1] - cradle_tie_w];
module cradle_tab_ties() for (s = cradle_tab_sites) _at_face(s) for (xt = _tie_x(s))
    translate([xt + 0.05, -cradle_gap - cradle_tab_t + 0.05, 0.05]) cube([cradle_tie_w - 0.1, cradle_tab_t - 0.1, cradle_tab_z()[0] - 0.1]);
// where a flat overhang would be: under the lip, outside the tab, up to just under the lip's root
module cradle_lip_overhang_zone() for (s = cradle_tab_sites) _at_face(s) let(x = _tab_x(s), y0 = -cradle_gap - cradle_tab_t)
    translate([x[0], y0 - cradle_pull - 1, 0]) cube([x[1] - x[0], cradle_pull + 0.5, cradle_tab_z()[0] + 0.45]);
module cradle_tooth(s) _at_face(s) {               // underside up cradle_tooth_release (holds, lets go on a firm pull), 45 deg ramp on top
    x = _tab_x(s);  t = cradle_tooth_z();  g = cradle_gap;  r = cradle_tooth + g;
    translate([x[0], 0, 0]) rotate([90, 0, 90]) linear_extrude(x[1] - x[0])
        polygon([[-g - 0.01, t[0]], [cradle_tooth, t[0] + cradle_tooth_rise()], [cradle_tooth, t[1] - r], [-g - 0.01, t[1]]]);
}
module cradle_tooth_tip_zone() for (s = cradle_tab_sites) _at_face(s) let(x = _tab_x(s))
    translate([x[0], cradle_tooth - 0.3, cradle_tooth_z()[0]]) cube([x[1] - x[0], 0.3, 0.3]);
module cradle_teeth() for (s = cradle_tab_sites) cradle_tooth(s);
// the gaps that must stay empty: both side slots and the one under the free end
module cradle_tab_gaps() for (s = cradle_tab_sites) _at_face(s) {
    x = _tab_x(s);  z = cradle_tab_z();  g = cradle_gap;  e = 0.05;
    for (x0 = [x[0] - cradle_tab_slot + e, x[1] + e]) translate([x0, -g - cradle_t + e, 0]) cube([cradle_tab_slot - 2 * e, cradle_t - 2 * e, z[1] - e]);
    translate([x[0] + cradle_tie_w + e, -g - cradle_t + e, e]) cube([x[1] - x[0] - 2 * cradle_tie_w - 2 * e, cradle_t - 2 * e, z[0] - 2 * e]);
}

// the cradle in the box's frame; ribs and teeth can be left out for the checks
module cradle(ribs = true, teeth = true) {
    difference() { _walls(); for (s = cradle_tab_sites) _tab_slots(s); cradle_back_low(); cradle_meter_gap(); }
    for (s = cradle_tab_sites) _tab_body(s);
    if (teeth) cradle_teeth();
    if (ribs) cradle_ribs();
}
// print orientation: the chassis face on the bed
module print_cradle() translate([0, 0, cradle_floor_t]) cradle();

// --- for the checks ---
module box_outline() cube([W, D, cradle_h + 1]);
module box_floor_screw_heads() for (s = box_floor_screws()) translate([s[0], s[1], -3]) cylinder(d = m3_head_d, h = 3, $fn = 32);

// --- test piece: the front-left corner (a tab, a front rib, a side rib, a boss), to tune the press and the tab ---
module cradle_test_box() intersection() { cradle(); translate([-15, -15, -cradle_floor_t - 1]) cube([48, 51, cradle_h + 5]); }
module print_cradle_test() translate([0, 0, cradle_floor_t]) cradle_test_box();

// --- drill template: lay it on the chassis where the cradle goes, FRONT arrow to the box's front, mark 4 holes ---
cradle_template_t = 1.2;
function cradle_template_holes() = cradle_screws();
module cradle_drill_template() linear_extrude(cradle_template_t) difference() {
    o = cradle_out();
    hull() {
        translate([o[0], o[1]]) square([o[2] - o[0], o[3] - o[1]]);
        for (p = cradle_screws()) translate(p) circle(d = cradle_boss_d, $fn = 40);
    }
    for (p = cradle_template_holes()) translate(p) circle(d = cradle_pilot, $fn = 24);
    translate([10, 12]) square([W - 20, D - 24]);                                   // the middle, open
    polygon([[W / 2 - 4, 9], [W / 2 + 4, 9], [W / 2, 2]]);                          // FRONT: points to the box's front
}
