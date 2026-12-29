// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// The raised tray: a plain tray for the standing box on a pedestal, tray_h over the droid's floor and tray_shift away
// from the wall next to it (at +x). No tabs: tray_foam of room per side for foam strips, walls only at the 4 corners
// (nothing in front of the meter, the jacks or the vents), so the box goes in either way round (180 deg), and a lug
// front and back with two slots each for a 20 mm velcro strap over the roof.
// 4 M3 x 12 from above into inserts in the chassis: 2 by the wall, 2 through the tray's floor window (box out).
// Prints standing, no supports: 45 deg gussets and corbels, short bridges between the gussets.
// Same frame as the box: its floor at z = 0, W x D from the origin.
include <params.scad>

tray_h = 40;  tray_shift = 25;           // floor of the droid -> tray's underside; how far it overhangs the foot
tray_foam = 3;                           // room per side round the box
tray_wall = 3;  tray_wall_h = 25;  tray_floor = 3;
tray_corner = [8, 14];                   // the corner walls reach this far past the box's corner (along x, along y)
tray_t = 5;                              // pedestal walls and foot plate
tray_win = [24, 6, 60, D - 6];           // window in the floor: the two inner screws, air
tray_lug_x = [4, W - 4];  tray_lug_out = 9;   // strap lugs, front and back
tray_slot = [22, 4];  tray_slot_y = 1;   // slot (x, y), and how far past the tray's edge it starts
tray_boss = [11, 7];

function tray_in(f = tray_foam) = [-f, -f, W + f, D + f];
function tray_out(f = tray_foam) = let(i = tray_in(f), t = tray_wall) [i[0] - t, i[1] - t, i[2] + t, i[3] + t];
function tray_z0() = -tray_floor - tray_h;                               // the droid's floor
function tray_foot() = let(o = tray_out()) [o[0] + tray_shift, o[1], o[2] + tray_shift, o[3]];
function tray_screws() = [for (x = [32, 83], y = [13, D - 13]) [x, y]];
function tray_gusset_y() = let(o = tray_out(), e = 10) [[o[1], o[1] + e], [(D - tray_t) / 2, (D + tray_t) / 2], [o[3] - e, o[3]]];

module _tbox(r, z0, z1) translate([r[0], r[1], z0]) cube([r[2] - r[0], r[3] - r[1], z1 - z0]);
module _xz(y0, y1) translate([0, y1, 0]) rotate([90, 0, 0]) linear_extrude(y1 - y0) children();   // (x, z) profile
module _both_ends() { children(); translate([0, D, 0]) mirror([0, 1, 0]) children(); }

module _tray_walls(f = tray_foam) {
    i = tray_in(f);  o = tray_out(f);  c = tray_corner;
    difference() {
        _tbox(o, -0.01, tray_wall_h);
        _tbox(i, -1, tray_wall_h + 1);
        _tbox([c[0], o[1] - 1, W - c[0], o[3] + 1], -1, tray_wall_h + 1);
        _tbox([o[0] - 1, c[1], o[2] + 1, D - c[1]], -1, tray_wall_h + 1);
    }
}
module _tray_lug() {                     // the front one; 45 deg underneath
    o = tray_out();  l = tray_lug_out;  zt = -tray_floor;
    difference() {
        translate([tray_lug_x[0], 0, 0]) rotate([90, 0, 90]) linear_extrude(tray_lug_x[1] - tray_lug_x[0])
            polygon([[o[1] + 0.01, 0], [o[1] - l, 0], [o[1] - l, zt], [o[1] + 0.01, zt - l]]);
        for (s = [-1, 1]) translate([W / 2 + s * (tray_slot[0] / 2 + 2) - tray_slot[0] / 2, o[1] - tray_slot_y - tray_slot[1], zt - l - 1])
            cube([tray_slot[0], tray_slot[1], l + tray_floor + 2]);
    }
}
module _tray_column() {
    o = tray_out();  f = tray_foot();  z0 = tray_z0();  t = tray_t;  zt = -tray_floor;  w = tray_win;
    in = [f[0] + t, o[1] + t, o[2] - t, o[3] - t];
    c = max(w[1] - in[1], in[2] - w[2]);                                 // 45 deg up to the floor's window
    difference() {
        _tbox([f[0], o[1], o[2], o[3]], z0, zt + 0.01);
        _tbox(in, z0 - 1, zt - c);
        hull() { _tbox(in, zt - c - 0.01, zt - c);  _tbox([in[0], w[1], w[2], w[3]], zt + 0.01, zt + 0.02); }
    }
}
module _tray_gussets() {
    o = tray_out();  f = tray_foot();  zt = -tray_floor;  s = tray_shift;  z0 = tray_z0();
    for (y = tray_gusset_y()) _xz(y[0], y[1])                            // under the overhang
        polygon([[o[0], zt + 0.01], [f[0] + 0.01, zt + 0.01], [f[0] + 0.01, zt - s]]);
    for (y = [o[1], (D - tray_t) / 2, o[3] - tray_t]) _xz(y, y + tray_t)   // on the foot, wall side
        polygon([[o[2] - 0.01, z0], [f[2] - 1, z0], [f[2] - 1, z0 + tray_t], [o[2] - 0.01, z0 + tray_t + s - 1]]);
}
module _tray_plate() let(f = tray_foot(), z0 = tray_z0()) {
    difference() {
        _tbox(f, z0, z0 + tray_t);
        _tbox([f[0] + 2 * tray_t, 22, tray_out()[2] - 2 * tray_t, D - 22], z0 - 1, z0 + tray_t + 1);
    }
    for (p = tray_screws()) translate([p[0], p[1], z0]) cylinder(d = tray_boss[0], h = tray_boss[1], $fn = 40);
}
module tray_screw_holes(d = m3_clear) for (p = tray_screws()) translate([p[0], p[1], tray_z0() - 1]) cylinder(d = d, h = tray_boss[1] + 2, $fn = 24);

module tray_raised() difference() {
    union() {
        difference() { _tbox(tray_out(), -tray_floor, 0);  _tbox(tray_win, -tray_floor - 1, 1); }
        _tray_walls();  _tray_column();  _tray_gussets();  _tray_plate();
        _both_ends() _tray_lug();
    }
    tray_screw_holes();
}
module print_tray_raised() translate([0, 0, -tray_z0()]) tray_raised();

// drill template: the foot's outline; the arrow points to the wall
module tray_template() linear_extrude(1.2) difference() {
    f = tray_foot();
    translate([f[0], f[1]]) square([f[2] - f[0], f[3] - f[1]]);
    for (p = tray_screws()) translate(p) circle(d = 2, $fn = 24);
    translate([f[0] + 8, 22]) square([42, D - 44]);
    translate([f[2] - 3, D / 2]) polygon([[0, 0], [-10, -5], [-10, 5]]);
}

// --- for the checks ---
module tray_turned(k) if (k == 1) translate([W, D, 0]) rotate([0, 0, 180]) children(); else children();
module tray_box_room(f = tray_foam) _tbox([-f + 0.05, -f + 0.05, W + f - 0.05, D + f - 0.05], 0.05, H);
module tray_meter_zone() _tbox([-40, meter_c[0] - meter_bezel[0] / 2, 0, meter_c[0] + meter_bezel[0] / 2], 0.05, H);
// under the overhang, between the gussets: free from the droid's floor to the tray
module tray_free_zone() let(o = tray_out(), g = tray_gusset_y()) for (k = [0, 1])
    _tbox([o[0], g[k][1] + 0.1, tray_foot()[0] - 0.1, g[k + 1][0] - 0.1], tray_z0(), -tray_floor - 0.1);
module tray_driver_zone() for (p = tray_screws()) translate([p[0], p[1], tray_z0() + tray_boss[1] + 0.1]) cylinder(d = 7, h = 90, $fn = 24);
