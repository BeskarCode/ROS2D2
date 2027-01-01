// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Scenes for the rack box's assembly guide: assembled, exploded and the 8 steps (images only).
//   openscad -o step3.png -D 'scene="step"' -D 'step=3' assembly.scad
include <params.scad>
include <ghosts.scad>
include <wall.scad>
include <base.scad>
include <shell.scad>
include <frame.scad>
include <fasteners.scad>
include <models.scad>
include <light_pipes.scad>
include <cradle.scad>
include <fan_grille.scad>

scene = "assembled";
step = 1;
IMU_BLUE = [0.15, 0.35, 0.75];
leds = false;                    // true: the LED face with its lenses

WHITE = [0.96, 0.96, 0.94];  GREY = [0.80, 0.80, 0.82];  ROD = [1, 0.55, 0.1];

// which part of the box each piece of hardware travels with
function grp(f) =
    f[1] == 1 ? (f[2][1] >= D - 0.01 || f[3] == [0, 1, 0] || f[3] == [0, -1, 0] ? "base" : f[3] == [-1, 0, 0] && f[2][0] < div_x[0] ? "wall"
               : f[2][0] < div_x[0] && f[3] != [-1, 0, 0] ? "wall" : "base") :
    f[1] == 2 ? "conv" : f[1] == 3 ? "pi" : f[1] == 4 ? "xt60" : f[1] == 5 ? "pico" :
    f[1] == 6 ? "base_bottom" : f[1] == 7 ? "shell" : "ears";

module hw_group(g, e = 0) {
    for (f = fasteners()) if (grp(f) == g) {
        if (f[0] == "nut_m3") color("silver") translate(f[2] + f[3] * e) along(f[3]) hw_shape("nut_m3");
        else color(hw_colour(f[0])) hw(f, e);
    }
}

module arrow(from, to) {
    v = to - from; l = norm(v);
    color("red") translate(from) rotate([0, acos(v[2] / l), atan2(v[1], v[0])]) {
        cylinder(d = 1, h = l - 6, $fn = 8);
        translate([0, 0, l - 6]) cylinder(d1 = 4, d2 = 0, h = 6, $fn = 16);
    }
}

module logos() {
    translate([-0.03, 0, 0]) {
        color([0.05, 0.13, 0.25]) logo_svg("navy", leds = leds);
        color([0.25, 0.45, 0.75]) logo_svg("blue", leds = leds);
        color([0.45, 0.47, 0.5]) logo_svg("grey", leds = leds);
    }
}

// the battery meter: bezel, screen and its two buttons (seen from outside: right is -Y)
module model_meter() {
    color(BLK) ghost_meter();
    color([0.55, 0.75, 0.95]) translate([-3.2, meter_c[0] - 11, meter_c[1] - 6]) cube([0.3, 26, 14]);
    color(WHITE) for (z = [-7, 7]) translate([-3.6, meter_c[0] - 21, meter_c[1] + z]) rotate([0, 90, 0]) cylinder(d = 6.5, h = 1, $fn = 32);
}

module pared_assembly(board = true, rod = true, e_board = 0, e_rod = 0, e_screw = 0) {
    color(WHITE) pared(leds = leds); logos();
    if (leds) color([1, 0.35, 0.25, 0.85]) lentes_montadas();
    hw_group("wall");
    model_meter();
    if (rod) translate([e_rod, 0, 0]) color(ROD) pulsador();
    if (board) translate([e_board, 0, 0]) { model_pico_board(); hw_group("pico", e_screw); }
}

// the HDMI panel jack on the back (flange outside, body in)
module model_hdmi() hdmi_turned() {
    color(BLACK) {
        translate([hdmi_c[0] - hdmi_flange[0] / 2, D, hdmi_c[1] - hdmi_flange[1] / 2]) cube([hdmi_flange[0], hdmi_flange_t, hdmi_flange[1]]);
        translate([hdmi_c[0] - hdmi_body[0] / 2, D - wall - hdmi_depth + 3, hdmi_c[1] - hdmi_body[1] / 2]) cube([hdmi_body[0], hdmi_depth - 3 + wall, hdmi_body[1]]);
    }
    color(METAL) translate([hdmi_c[0] - 7, D + hdmi_flange_t - 3, hdmi_c[1] - 2.5]) cube([14, 3.01, 5]);
}

module base_assembly(conv = true, pi = true, power = true) {
    color(GREY) base(); hw_group("base");
    if (power) { model_xt60(); model_switch(); hw_group("xt60"); }
    if (conv) { model_conv(); hw_group("conv"); }
    if (pi) { model_pi(); color(GREY) marco("pi4"); model_hdmi(); hw_group("pi"); }
}

module tapa_part(alpha = 1) { color([0.55, 0.57, 0.62, alpha]) tapa(); }

// standing: an ear in each site by the floor, a blank in the others; e pulls them out along their screws
module ears_assembly(e = 0) for (s = ear_sites) at_ear(s) translate([0, 0, -e]) color(GREY) {
    if (s[1] == "vertical") _ear(); else _ear_plate();
}

// the Pico's micro-USB out of the notch in the back, into a Pi USB port
module usb_cable() {
    n = [usb_notch_c[0], D, usb_notch_c[1]];
    u = [pi_x_pcb() + pcb_t + 8, D, pi_z0() + 27];
    pts = [n - [0, 6, 0], n + [0, 8, 0], n + [12, 16, -6], u + [-6, 16, 4], u + [0, 12, 0], u + [0, 2, 0]];
    color([0.1, 0.1, 0.1]) for (i = [0 : len(pts) - 2]) hull() { translate(pts[i]) sphere(d = 3.5, $fn = 12); translate(pts[i + 1]) sphere(d = 3.5, $fn = 12); }
    color(METAL) translate(u + [-6, 0, -2.5]) cube([12, 14, 5]);
}

// --- the wiring, for the pictures -------------------------------------------------------------
RED = [0.85, 0.1, 0.1];  BLK = [0.1, 0.1, 0.1];  YEL = [0.95, 0.8, 0.1];  SENS = [0.55, 0.55, 0.58];
module cable(pts, c, d = 2.2) {
    color(c) for (i = [0 : len(pts) - 2]) hull() { translate(pts[i]) sphere(d = d, $fn = 10); translate(pts[i + 1]) sphere(d = d, $fn = 10); }
}
// the battery meter's two wires, from the converter's IN+ (after the switch) and IN-: through the divider's top
// pass to the Pico's side, down in front of the Pico board, by the fixed front, to the meter's back
module meter_wires() {
    p = conv_p0();  zp0 = p[2] + div_pass_top[2];  zm = meter_c[1];  tp = (div_x[0] + div_x[1]) / 2;
    cw = function(i) p + [4.75 + i * 3.5, -conv_wires + 1, 31];            // as in wiring()
    xb = meter_depth + 1.3;                                                // between the meter and the divider
    for (w = [[0, 6.9, 3, 4, -5, RED], [1, 4.2, 7.5, -2, 5, BLK]])         // lead, y down the front, z in the pass, z and y at the meter
        cable([cw(w[0]), [div_x[1] + 3, w[1], zp0 + w[2]], [tp, w[1], zp0 + w[2]], [14, w[1], zp0 + w[2]], [14, w[1], zm + w[3]],
               [xb, 10, zm + w[3]], [xb, meter_c[0] + w[4], zm + w[3]], [meter_depth, meter_c[0] + w[4], zm + w[3]]], w[5], 1.8);
}
module wiring() {
    meter_wires();
    p = conv_p0();
    cw = function(i) p + [4.75 + i * 3.5, -conv_wires + 1, 31];          // ends of the converter's 4 leads (in+, in-, out+, out-)
    xt = [xt60_c[0], wall + xt60_depth - xt60_flange_t, xt60_c[1]];      // back of the XT60's body (on the front)
    sw = [sw_c()[0], wall + sw_depth, sw_c()[1]];                            // back of the switch
    tp = (div_x[0] + div_x[1]) / 2;                                      // through the divider
    // 24 V (v4: the switch is on the Pico's side): XT60 + -> the divider's top pass -> switch -> back through
    // the pass -> converter IN+ ; XT60 - -> IN-, on the Pi's side
    zp0 = conv_p0()[2] + div_pass_top[2];                                   // the top pass: y 0-10, from this z up
    cable([xt + [3.2, 0, 0], xt + [3.2, 3, 8], [tp, 4, zp0 + 6], [sw[0] + 4, 4, zp0 + 10], sw + [4, 0, -6], sw + [4, 0, 0]], RED);
    cable([sw + [-4, 0, 0], sw + [-4, 0, -8], [tp, 7, zp0 + 3], [cw(0)[0], 7, cw(0)[2]], cw(0)], RED);
    cable([xt + [-3.2, 0, 0], xt + [-4, 3, 10], cw(1) + [0, -4, 0], cw(1)], BLK);
    // 5 V: converter OUT -> down between the front and the Pi's front edge -> under the Pi -> the straight
    // USB-C's cable (v4) ; and -> top pass -> over the Pico board -> J1
    pc = [pi_xp() + 1.6, pi_y0() + 11.2 - usbc_straight[1] / 2, pi_z0() - usbc_straight[2] + 3];   // where its cable leaves the plug
    yf = (wall + pi_y0()) / 2;                                              // in front of the Pi
    for (k = [0, 1]) cable([cw(2 + k), cw(2 + k) + [0, -1, -6], [45 + 2 * k, yf, pi_z0() + pi_w], [pc[0] - 1 + 2 * k, yf, pc[2]], pc + [-1 + 2 * k, 0, 0]], [YEL, BLK][k], 2.2);
    // ... and through the divider's top pass, behind the Pico board, round its bx = 0 edge to J1
    j1 = pico2world(0, 59) + [-5, 0.8, 0];
    zp = cw(2)[2] + 8;
    for (k = [0, 1]) cable([cw(2 + k), cw(2 + k) + [0, -2, 6 + 2 * k], [tp, 6 + k, zp + 2 * k], [19.5 + k, 8 + k, zp + 2 * k],
                            [19.5 + k, 91 - k, zp + 2 * k], [19.5 + k, 91 - k, j1[2] + 8], [j1[0], 91 - k, j1[2] + 4], j1 + [0, 0, -1.5 + 3 * k]], [YEL, BLK][k], 1.8);
    // HDMI (v4): the FPC ribbon from the straight head -> 20 mm off the floor to the back (over the floor
    // IMU, beside the divider IMU: ghost_ribbon) -> up by the back -> the panel jack
    ph = [pi_xp() + 1.6, ribbon_y0() + 1, ribbon_z];  xr = W - wall - 4.5 - ribbon_w / 2;
    cable([ph, [xr, ph[1], ribbon_z], [xr, 85, ribbon_z], [57, 85, ribbon_z], [57, 85, hdmi_c[1]], [hdmi_c[0], D - wall - hdmi_depth + 3, hdmi_c[1]]], BLK, 3);
    // the Pico's micro-USB: straight up from the Pico, bent under the roof, along to the back notch
    u = pico2world(40, 0) + [-usb_plug[2], 0, 0];
    zb = u[2] + pico_usb_clear - 8;
    cable([u, [u[0], u[1], zb], [usb_notch_c[0], u[1], zb], [usb_notch_c[0], D - 6, usb_notch_c[1]]], BLK, 3.5);
    // sensor cables: straight out of each Dupont, through the bays
    for (r = dupont_rows) let(c = pico2world((r[0] + r[2]) / 2, (r[1] + r[3]) / 2))
        cable([[c[0] - dupont_top, c[1], c[2]], [-25, c[1], c[2]]], SENS, 2.5);
}

if (scene == "abierta") { base_assembly(); pared_assembly(); hw_group("base_bottom"); wiring(); }
else if (scene == "assembled") { base_assembly(); pared_assembly(); hw_group("base_bottom"); usb_cable(); wiring(); tapa_part(0.25); hw_group("shell"); ears_assembly(); }
else if (scene == "assembled_back") { base_assembly(); pared_assembly(); hw_group("base_bottom"); usb_cable(); wiring(); tapa_part(); hw_group("shell"); ears_assembly(); }
else if (scene == "exploded") {
    base_assembly(conv = false, pi = false);
    translate([45, 0, 0]) { model_conv(); hw_group("conv", 12); }
    translate([75, 0, 0]) { model_pi(); hw_group("pi", 12); }
    translate([0, 30, 0]) { color(GREY) marco("pi4"); model_hdmi(); }
    translate([-110, 0, 0]) pared_assembly(e_board = 45, e_rod = 16, e_screw = 12);
    hw_group("base_bottom", 14);
    translate([0, 0, 160]) { tapa_part(); hw_group("shell", 14); }
}
else if (scene == "step") {
    if (step == 1) {                                            // inserts
        color(GREY) base(); hw_group("base", 12);
        translate([-60, 0, 0]) { color(WHITE) pared(); hw_group("wall", 12); }
    }
    else if (step == 2) {                                       // converter onto the divider
        color(GREY) base(); hw_group("base");
        translate([35, 0, 0]) { model_conv(); hw_group("conv", 12); }
        arrow(conv_p0() + [95, conv[1] / 2, conv[2] / 2], conv_p0() + [60, conv[1] / 2, conv[2] / 2]);
    }
    else if (step == 3) {                                       // Pi onto the divider
        base_assembly(pi = false);
        translate([45, 0, 0]) model_pi();
        translate([0, 25, 0]) { color(GREY) marco("pi4"); model_hdmi(); }
        hw_group("pi", 12);
        arrow([pi_x_pcb() + 115, pi_y0() + 40, pi_z0() + 28], [pi_x_pcb() + 75, pi_y0() + 40, pi_z0() + 28]);
    }
    else if (step == 4) {                                       // XT60 + switch on the fixed front
        color(GREY) base(); hw_group("base");
        translate([0, 35, 0]) { model_xt60(); model_switch(); }
        for (f = fasteners()) if (f[1] == 4) color("silver") hw(f, 10);
        arrow([xt60_c[0], 75, xt60_c[1]], [xt60_c[0], 45, xt60_c[1]]);
    }
    else if (step == 5) {                                       // rod + Pico board onto the main face
        pared_assembly(e_board = 45, e_rod = 16, e_screw = 12);
        arrow([pico_x() + 95, 50, 60], [pico_x() + 52, 50, 60]);
    }
    else if (step == 6) {                                       // main face onto the base
        base_assembly();
        translate([-45, 0, 0]) pared_assembly();
        hw_group("base_bottom", 14);
        arrow([-80, D / 2, 60], [-50, D / 2, 60]);
    }
    else if (step == 7) {                                       // shell
        base_assembly(); pared_assembly(); hw_group("base_bottom");
        translate([0, 0, 80]) { tapa_part(); hw_group("shell", 14); }
        arrow([W / 2 + 15, D / 2, H + 150], [W / 2 + 15, D / 2, H + 90]);
    }
    else if (step == 8) {                                       // USB out the back, onto the R2
        base_assembly(); pared_assembly(); hw_group("base_bottom");
        tapa_part(0.35); hw_group("shell"); usb_cable(); wiring();
        ears_assembly(16); hw_group("ears", 16);
    }
    else if (step == 9) {                                       // optional: the IMU in the base (before step 3)
        base_assembly(pi = false);
        color(IMU_BLUE) translate([0, 0, 45]) ghost_imu_floor();      // box standing: on the floor
        color(IMU_BLUE) translate([25, 0, 0]) ghost_imu_wall();       // box lying: on the divider
        arrow(imu_floor_c() + [0, 0, 80], imu_floor_c() + [0, 0, 52]);
        arrow(imu_wall_c() + [60, 0, 0], imu_wall_c() + [32, 0, 0]);
    }
}
else if (scene == "cradle") {        // the box standing in its cradle, seen from the back: the low stretch under the Pi's frame
    base_assembly(); pared_assembly(); hw_group("base_bottom"); usb_cable(); tapa_part(); hw_group("shell");
    color(GREY) blanks_mounted([for (s = ear_sites) if (s[1] == "horizontal" || (s[0] == "back" && s[2] > 10)) s]);
    color([0.20, 0.45, 0.85]) cradle();
}
else if (scene == "meter_wiring") {   // the main face left out: the Pico's side from inside, with the meter's wires
    base_assembly(); model_pico_board(); model_meter(); meter_wires();
}
else if (scene == "shell_fan") { color(GREY) tapa(fan = true); ghost_fan(); }
else if (scene == "fan_grille") { color(GREY) tapa(fan = true); color([0.20, 0.45, 0.85]) translate([22, 0, 0]) fan_grille_placed(); }   // about to go in, from outside
