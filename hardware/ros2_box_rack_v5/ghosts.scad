// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Ghosts of what goes inside (with the room their plugs and cables need), assembled positions.
// Printed parts are tested against them: part ∩ ghost must be empty.
include <params.scad>

module box_from(p0, p1) {        // any two opposite corners
    lo = [for (i = [0 : 2]) min(p0[i], p1[i])]; hi = [for (i = [0 : 2]) max(p0[i], p1[i])];
    translate(lo) cube(hi - lo);
}

// a box over a board rectangle (bx0..bx1, by0..by1), from the board face out to depth d (towards -X)
module on_board(bx0, by0, bx1, by1, d) {
    a = pico2world(bx1, by1); b = pico2world(bx0, by0);
    box_from([pico_x() - d, a[1], a[2]], [pico_x(), b[1], b[2]]);
}

module ghost_pico() {
    on_board(0, 0, pico_w, pico_h, -pcb_t);                       // the board (towards +X)
    translate([pcb_t, 0, 0]) on_board(0, 0, pico_w, pico_h, -3);  // leads at the back
    difference() {
        union() {
            on_board(0, 0, pico_w, pico_h, oled_thick);           // low parts, OLED
            on_board(0, 6, 14, 58, pico_gap - 0.5);               // US1-5 headers + Dupont
            on_board(50, 6, 69.1, 54, pico_gap - 0.5);            // VL1-4 (housings end at bx 69, by 52.3; their LEDs at bx 72.6 stay free)
            on_board(24, 65, 42, 73, pico_gap - 0.5);             // EXP header (its Dupont housings end at bx 41.5)
            on_board(29, 0, 51, 55, 13);                          // the Pico on its sockets
            on_board(0, 52, 11, 66, 11);                          // 5 V terminal J1
        }
        for (h = pico_holes) translate(pico2world(h[0], h[1]) + [1, 0, 0]) rotate([0, -90, 0])
            cylinder(d = 8.4, h = pico_gap + 2, $fn = 32);
        translate(pico2world(sw1[0], sw1[1]) + [-sw1_h, 0, 0]) rotate([0, -90, 0])   // push rod path
            cylinder(d = 9, h = pico_gap, $fn = 32);
        // a well over each LED: within 2 mm of it there is nothing (its 0603 resistor is 2.9 mm away,
        // 0.5 mm tall); the LED itself is ghost_leds()
        for (i = [0 : len(pico_leds) - 1]) if (led_tube(pico_leds[i])) translate(pico2world(pico_leds[i][1], pico_leds[i][2]) + [0.01, 0, 0])
            rotate([0, -90, 0]) cylinder(d = led_well_d, h = pico_gap, $fn = 32);
    }
    // J1's wires come in over the board's bx = 0 edge
    a = pico2world(0, 66); b = pico2world(0, 52);
    box_from([pico_x() - 11, a[1], a[2]], [pico_x(), min(a[1] + 2.5, D - wall - 0.01), b[2]]);
}

// the Pico's straight micro-USB: the plug up from the top edge, its bend towards the notch in the back
module ghost_usb() {
    u = pico2world(40, 0) + [0, 0, 0.01];
    x0 = pico_x() - usb_plug[2] - usb_plug[0] / 2;  bend = u[2] + pico_usb_clear - 8;
    box_from([x0, u[1] - usb_plug[1] / 2, u[2]], [x0 + usb_plug[0], u[1] + usb_plug[1] / 2, bend]);
    box_from([x0, u[1] - usb_plug[1] / 2, bend], [usb_notch_c[0] + usb_notch[0] / 2, u[1] + usb_plug[1] / 2, H - wall - 0.01]);
}

// the Pico board's LEDs (0603, 1.6 x 0.8, LED1-4 turned 90 deg), D2 (SMA) and the QWIIC plug J3 with its
// cable straight towards the wall: what is near the light pipes
module ghost_leds() {
    for (i = [0 : len(pico_leds) - 1]) let(l = pico_leds[i], a = l[1] > 70 ? [0.4, 0.8] : [0.8, 0.4])
        translate([-led_base(l), 0, 0]) on_board(l[1] - a[0], l[2] - a[1], l[1] + a[0], l[2] + a[1], led_h);
    on_board(35 - 2.2, 59.5 - 1.4, 35 + 2.2, 59.5 + 1.4, 2.3);           // D2
    on_board(37 - 3, 64.5 - 2.15, 37 + 3, 64.5 + 2.15, 4.3);             // J3
    on_board(37 - 3, 64.5 - 1.5, 37 + 3, 64.5 + 1.5, pico_gap - 1);      // its cable, to wall + 1
}

module ghost_pico_pcb() { on_board(0, 0, pico_w, pico_h, -pcb_t); }

module ghost_pi_pcb() { box_from([pi_x_pcb(), pi_y0(), pi_z0()], [pi_x_pcb() + pcb_t, pi_y0() + pi_l, pi_z0() + pi_w]); }

// the jacks on the back edge; model = "pi4", "pi5" or "both" (the ghost: whichever goes in, it must fit)
module pi_ports(ext = 0, model = "both", m = 0) {
    xp = pi_xp(); z0 = pi_z0(); ye = pi_y0() + pi_l + pi_port_out + ext;
    ps = model == "pi4" ? pi4_ports : model == "pi5" ? pi5_ports : concat(pi4_ports, pi5_ports);
    for (p = ps) box_from([xp - m, ye - 21 - ext, z0 + p[1] - port_half(p[0]) - m],
                          [xp + port_tall(p[0]) + m, ye + m, z0 + p[1] + port_half(p[0]) + m]);
}

module ghost_pi() {
    xp = pi_x_pcb(); y0 = pi_y0(); z0 = pi_z0();
    ghost_pi_pcb();
    difference() {                                                      // solder side
        box_from([xp - 2, y0, z0], [xp, y0 + pi_l, z0 + pi_w]);
        for (h = pi_holes) translate([xp - 3, y0 + h[0], z0 + h[1]]) rotate([0, 90, 0]) cylinder(d = 7, h = 4, $fn = 24);   // keep-out round the holes (M2.5 insert standoffs, d 6.5)
    }
    box_from([xp + pcb_t, y0, z0], [xp + pcb_t + pi_fan_clear, y0 + pi_l, z0 + pi_w]);   // parts + fan
    pi_ports();
    ghost_straight_plugs();
}

// v4: the straight USB-C and the straight FPC micro-HDMI head under the Pi's bottom edge, each with the first
// 8 mm of its cable / ribbon after the bend (the rest is flexible: the USB-C cable goes up by the front to the
// converter, the ribbon to the HDMI jack on the back)
cable_d = 4.5;     // the first 8 mm of cable or ribbon below each straight plug: a USB-C power cable is 3.5-4.5 mm
module ghost_straight_plugs() {
    cx = pi_xp() + 1.6; z0 = pi_z0();                    // the receptacles' centre, over the parts face
    for (p = [[pi_y0() + 11.2, usbc_straight, -1], [pi_y0() + pi_hdmi0, fpc_head, 1]]) {
        y = p[0]; s = p[1]; dir = p[2];                  // the USB-C cable leaves towards the front, the ribbon towards the back
        box_from([cx - s[0] / 2, y - s[1] / 2, z0 - s[2]], [cx + s[0] / 2, y + s[1] / 2, z0]);
        box_from([cx - cable_d / 2, y + dir * s[1] / 2, z0 - s[2]], [cx + cable_d / 2, y + dir * (s[1] / 2 + 8), z0 - s[2] + 6]);
    }
}

// v4: the FPC HDMI ribbon's way under the Pi (flat: 15 wide, 1 thick). It leaves the straight head towards
// the back, folds sideways and runs to the back 20 mm off the floor: over the floor IMU, beside the divider
// IMU, under the Pi; then up by the back to the panel jack, as in v3 (not drawn: that part is unchanged).
ribbon_z = 20;  ribbon_w = 15;
function ribbon_y0() = pi_y0() + pi_hdmi0 + fpc_head[1] / 2;
module ghost_ribbon() {
    cx = pi_xp() + 1.6;  x1 = W - wall - 4.5;
    box_from([cx - 3, ribbon_y0(), ribbon_z - 0.5], [x1, ribbon_y0() + 2, ribbon_z + 0.5]);
    box_from([x1 - ribbon_w, ribbon_y0() + 2, ribbon_z - 0.5], [x1, 85, ribbon_z + 0.5]);
}

module ghost_hdmi() hdmi_turned() {        // the panel jack's body inside the back, Pico side
    box_from([hdmi_c[0] - hdmi_body[0] / 2, D - wall - hdmi_depth, hdmi_c[1] - hdmi_body[1] / 2],
             [hdmi_c[0] + hdmi_body[0] / 2, D - wall, hdmi_c[1] + hdmi_body[1] / 2]);
}

module ghost_conv() {
    p = conv_p0();
    box_from(p + [0.01, 0, 0], p + conv);        // its ears rest on the divider: 0.01 off, a touch is not a clash
    box_from([p[0] + 2, p[1] - conv_wires, p[2] + 24], [p[0] + 18, p[1], p[2] + 39]);   // wires out the front face
}

module ghost_xt60() on_front() {   // behind the front: flange, body, pins + wires towards +Y
    c = fm(xt60_c);
    box_from([wall + 0.01, c[0] - xt60_flange[1] / 2, c[1] - xt60_flange[0] / 2],
             [wall + xt60_depth - xt60_lip_l + xt60_wires, c[0] + xt60_flange[1] / 2, c[1] + xt60_flange[0] / 2]);
}
module ghost_xt60_lip() on_front() {    // the lip, through the wall
    c = fm(xt60_c);
    box_from([-1, c[0] - xt60_lip[1] / 2, c[1] - xt60_lip[0] / 2], [wall + 0.01, c[0] + xt60_lip[1] / 2, c[1] + xt60_lip[0] / 2]);
}

module ghost_switch() on_front() {      // behind the front, its wires bent right behind it
    c = fm(sw_c());
    box_from([wall, c[0] - sw_cut[0] / 2 + 0.1, c[1] - sw_cut[1] / 2 + 0.1],
             [wall + sw_depth + max(sw_wires, sw_terminals), c[0] + sw_cut[0] / 2 - 0.1, c[1] + sw_cut[1] / 2 - 0.1]);
}

// the Pico's USB cable to the notch in the back (the sensor cables leave straight out through the bays)
module ghost_cables() {
    n = usb_notch_c;
    box_from([n[0] - usb_notch[0] / 2, pico2world(40, 0)[1], n[1] - 6], [n[0] + usb_notch[0] / 2, D - wall, n[1] + 6]);
}

module ghost(name) {
    if (name == "pico") ghost_pico();
    else if (name == "pi") ghost_pi();
    else if (name == "conv") ghost_conv();
    else if (name == "xt60") ghost_xt60();
    else if (name == "switch") ghost_switch();
    else if (name == "cables") ghost_cables();
    else if (name == "hdmi") ghost_hdmi();
    else if (name == "leds") ghost_leds();
    else if (name == "usb") ghost_usb();
    else assert(false, str("unknown ghost ", name));
}

module ghost_all() { for (g = ["pico", "pi", "conv", "xt60", "switch", "cables", "hdmi", "leds", "usb"]) ghost(g); }
