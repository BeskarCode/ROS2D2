// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Mounts for the dome camera: the OV5647 "Raspberry Pi Camera (B) Rev 2.0" and its Waveshare ESP32-P4-WIFI6 board.
//   flat_base + flat_cradle : on any flat surface. Turns 30 deg each way (arc slots) and tilts in 10 deg steps (teeth).
//   eye_ring : inside the radar eye, a clear 100 mm ball. It is glued to the inside of the ball, no screw goes through
//       it. The camera screws to its 4 feet from behind, through its own holes, and comes off again.
//   eye_spacers : for a longer lens, between the feet and the camera, with longer screws.
//   board_holder : the board clips in without screws, its soldered pins down.
// Board and camera outline: Waveshare's drawings; holes measured on them. Lens: measured, focused at about 2 m.
//   openscad -o stl/eye_ring.stl -D 'part="eye_ring"' camera_mount.scad
part = "eye_photo";
tilt = 0;  pan = 0;       // pictures and checks
teeth = true;                         // false: quicker collision checks
$fn = 48;

// --- camera (x across, y up, z towards what it looks at; origin: back of its board, centre) --------
cam = [32, 32, 1.6];  cam_hole = 28;  cam_screw = 1.6;      // 4 M2 x 6 straight into the plastic
lens_h = 21;                          // board's front face -> front of the lens
lens_d = 14;  lens_head = 6;      // front part of the lens
holder = [17.5, 18, 12.5];  holder_ears = 25.5;
conn = [22, 5.5, 3];                  // ribbon connector, at the bottom edge
post_h = 0;                           // the board lies flat on its plate...
head = [10, 7.5, 2.4];                // ...with a pocket for each of the lens holder's 2 screw heads: x, diameter, depth

m3 = 3.4;  csk = 6.4;  csk_h = 1.7;  ins = [4.0, 6];        // M3 heat-set insert, 5.7 long

module ghost_cam() {
    translate([-cam[0] / 2, -cam[1] / 2, 0]) cube(cam);
    translate([-holder[0] / 2, -holder[1] / 2, cam[2]]) cube(holder);
    translate([-holder_ears / 2, -3, cam[2]]) cube([holder_ears, 6, 6]);
    translate([0, 0, cam[2]]) cylinder(d = 12, h = lens_h - lens_head + 0.01);
    translate([0, 0, cam[2] + lens_h - lens_head]) cylinder(d = lens_d, h = lens_head);
    translate([-conn[0] / 2, -cam[1] / 2 - 0.6, cam[2]]) cube(conn);
    translate([-8, -cam[1] / 2 - 12, cam[2] + 1]) cube([16, 12, 0.3]);                 // the ribbon, leaving straight down
    for (s = [-1, 1]) translate([s * 10, 0, -1.8]) cylinder(d = 4.5, h = 1.81);
}
module look_cam() {
    color([0.1, 0.5, 0.25]) difference() { translate([-cam[0] / 2, -cam[1] / 2, 0]) cube(cam); cam_holes(1.9, 9); }
    color([0.12, 0.12, 0.13]) { translate([-holder[0] / 2, -holder[1] / 2, cam[2]]) cube(holder);
        translate([-holder_ears / 2, -3, cam[2]]) cube([holder_ears, 6, 6]);
        translate([0, 0, cam[2]]) cylinder(d = 12, h = lens_h - lens_head);
        translate([0, 0, cam[2] + lens_h - lens_head]) difference() { cylinder(d = lens_d, h = lens_head); translate([0, 0, lens_head - 2]) cylinder(d1 = 7, d2 = 12, h = 2.01); } }
    color([0.25, 0.25, 0.5]) translate([0, 0, cam[2] + lens_h - 2.2]) cylinder(d = 7, h = 0.3);
    color("white") translate([-conn[0] / 2, -cam[1] / 2 - 0.6, cam[2]]) cube(conn);
    color([0.85, 0.5, 0.1]) translate([-8, -cam[1] / 2 - 12, cam[2] + 1]) cube([16, 12, 0.3]);
}
module cam_holes(d, h) for (x = [-1, 1], y = [-1, 1]) translate([x * cam_hole / 2, y * cam_hole / 2, -h / 2]) cylinder(d = d, h = h, $fn = 24);

// plate that carries the camera: its top at z = -post_h in the camera's frame
tp = 4;  plate = [34, 34];
module cam_plate() {
    difference() {
        translate([-plate[0] / 2, -plate[1] / 2, -tp]) cube([plate[0], plate[1], tp]);
        for (x = [-1, 1], y = [-1, 1]) translate([x * cam_hole / 2, y * cam_hole / 2, -tp - 1]) cylinder(d = cam_screw, h = tp + 2, $fn = 20);
        for (s = [-1, 1]) translate([s * head[0], 0, -head[2]]) cylinder(d = head[1], h = 5, $fn = 32);
    }
}

// --- flat mount ---------------------------------------------------------------------------------
rc = 7;  tc = 6;  te = 4;  tb = 3;
n_teeth = 36;  t_ri = 2.6;  t_ro = rc - 0.5;  t_h = 0.8;  gap = t_h + 0.1;
xo = plate[0] / 2 + 1;  xe = xo - te;  xc = xe - gap;
fz = -post_h - tp - rc - 1;                                     // axle, in the camera's frame
tilt_max = 40;  turn = 30;  slot_r = 25;  disc_r = slot_r + 5;
zp = tb + 18.5;                                                 // axle over the surface: the plate's edge clears the base at tilt_max

module hirth(phase = 0) if (teeth) { a = 360 / n_teeth;
    for (k = [0 : n_teeth - 1]) let(t0 = phase + k * a)
        hull() for (p = [[t_ri, t0 - a / 2, 0], [t_ri, t0 + a / 2, 0], [t_ro, t0 - a / 2, 0], [t_ro, t0 + a / 2, 0], [t_ri, t0, t_h * t_ri / t_ro], [t_ro, t0, t_h]])
            translate([p[0] * cos(p[1]), p[0] * sin(p[1]), p[2]]) cube(0.01, center = true); }

module flat_cradle() difference() {
    union() {
        cam_plate();
        for (s = [-1, 1]) {
            hull() {
                translate([s > 0 ? xc - tc : -xc, 0, fz]) rotate([0, 90, 0]) cylinder(r = rc, h = tc);
                translate([s > 0 ? xc - tc : -xc, -rc, -post_h - tp - 0.01]) cube([tc, 2 * rc, 0.02]);
            }
            translate([s * xc, 0, fz]) rotate([0, s * 90, 0]) hirth();
        }
    }
    for (s = [-1, 1]) translate([s * (xc + t_h + 1), 0, fz]) rotate([0, -s * 90, 0]) cylinder(d = ins[0], h = ins[1] + t_h + 3, $fn = 24);
}
module arc_slot(w, z0, h) translate([0, 0, z0]) linear_extrude(h) for (s = [0, 180]) rotate(s) {
    for (a = [-turn, turn]) rotate(a) translate([0, slot_r]) circle(d = w, $fn = 24);
    polygon([for (a = [-turn : 5 : turn]) (slot_r + w / 2) * [sin(a), cos(a)], for (a = [turn : -5 : -turn]) (slot_r - w / 2) * [sin(a), cos(a)]]);
}
module flat_base() difference() {
    union() {
        cylinder(r = disc_r, h = tb, $fn = 96);
        for (s = [-1, 1]) {
            hull() {
                translate([s > 0 ? xe : -xo, 0, zp]) rotate([0, 90, 0]) cylinder(r = rc, h = te);
                translate([s > 0 ? xe : -xo, -rc - 2, 0]) cube([te, 2 * rc + 4, tb]);
            }
            translate([s * xe, 0, zp]) rotate([0, -s * 90, 0]) hirth(180 / n_teeth);
        }
    }
    for (s = [-1, 1]) translate([s * xo, 0, zp]) rotate([0, -s * 90, 0]) {
        translate([0, 0, -1]) cylinder(d = m3, h = te + 2, $fn = 24);
        translate([0, 0, -0.01]) cylinder(d1 = csk, d2 = m3, h = csk_h, $fn = 32);
    }
    arc_slot(m3, -1, tb + 2);
}
module on_flat(t) { translate([0, 0, zp]) rotate([-t, 0, 0]) translate([0, 0, -fz]) children(); }

// --- radar eye: z = 0 at the ball's centre, the camera looks along +z --------------------------------
ball_d = 100;  ball_t = 0.7;              // measure the wall of yours
ball_hole = lens_d + 0.8;
glue = 0.2;                               // gap for the glue
ring_r = 27;  ring_bore = lens_d + 1.4;  pocket_d = 27;
ins2 = [3.2, 4.5];  tail = [2.4, 11];     // M2 heat-set insert, 4 long; under it, room for a longer screw
relief_x = [11.6, 2.8];  relief_y = relief_x;          // free of the camera's parts: half width, height; same on the 4 sides, so the ring has no wrong way up
eye_front = sqrt(pow(ball_d / 2, 2) - pow(ball_hole / 2, 2));           // flush with the edge of the hole
foot_z = eye_front - lens_h;                                           // the feet: front face of the camera's board
cam_z = foot_z - cam[2];                                               // back of the camera's board
pocket_z = foot_z + holder[2] + 0.9;
module roof(r) rotate([90, 0, 0]) translate([0, 0, -40]) linear_extrude(80)            // 45 deg, with a 7 mm bridge on top
    polygon([[-r[0], -1], [r[0], -1], [r[0], r[1]], [3.5, r[1] + r[0] - 3.5], [-3.5, r[1] + r[0] - 3.5], [-r[0], r[1]]]);
module eye_ring() difference() {
    rotate_extrude($fn = 120) difference() {
        intersection() { circle(r = ball_d / 2 - ball_t - glue, $fn = 240); translate([ring_bore / 2, foot_z]) square([ring_r - ring_bore / 2, 40]); }
        // the pocket of the lens holder closes at 45 deg: it prints without support
        polygon([[0, 0], [pocket_d / 2, 0], [pocket_d / 2, pocket_z], [ring_bore / 2, pocket_z + (pocket_d - ring_bore) / 2], [0, pocket_z + 9]]);
    }
    translate([0, 0, foot_z]) { roof(relief_x); rotate(90) roof(relief_y); }
    for (x = [-1, 1], y = [-1, 1]) translate([x * cam_hole / 2, y * cam_hole / 2, foot_z - 0.01]) { cylinder(d = ins2[0], h = ins2[1], $fn = 24); cylinder(d = tail[0], h = tail[1], $fn = 20); }
}
module spacer(t) difference() { cylinder(d = 5, h = t, $fn = 40); translate([0, 0, -1]) cylinder(d = 2.4, h = t + 2, $fn = 24); }
module screws() color("silver") for (x = [-1, 1], y = [-1, 1]) translate([x * cam_hole / 2, y * cam_hole / 2, 0]) { cylinder(d = 1.9, h = 6, $fn = 20); translate([0, 0, -1.4]) cylinder(d = 3.8, h = 1.4, $fn = 24); }
module in_eye() translate([0, 0, cam_z]) children();
module half_ball() rotate_extrude($fn = 120) difference() {
    intersection() { circle(r = ball_d / 2, $fn = 240); translate([ball_hole / 2, 0]) square(60); }
    circle(r = ball_d / 2 - ball_t, $fn = 240);
}

// --- board: USB end at x = 0 ---------------------------------------------------------------------
pcb = [71.05, 21, 1.6];  under = 10;       // room under it for its soldered pins (8.5)
b0 = 3;  bf = 0.3;  lip = 1.2;
module board_holder() difference() {
    union() {
        translate([-2.5, -2.3, 0]) cube([pcb[0] + 2.5 + bf + 1.8, pcb[1] + 4.6, b0]);
        for (y = [0, pcb[1] - 4.2]) {                                            // USB end: the corners go in under two lips
            translate([-2.5, y, 0]) cube([5.5, 4.2, b0 + under]);
            translate([-2.5, y, 0]) cube([2.5 - bf, 4.2, b0 + under + pcb[2] + 2.3]);
            hull() { translate([-2.5, y, b0 + under + pcb[2] + 0.3]) cube([2.5 - bf, 4.2, 2]);
                     translate([-2.5, y, b0 + under + pcb[2] + 1.5]) cube([2.5 + lip, 4.2, 0.8]); }
        }
        for (s = [0, 1]) {                                                       // antenna end: held at the sides
            translate([57.5, s ? pcb[1] - 2.5 : 0, 0]) cube([11, 2.5, b0 + under]);
            translate([57.5, s ? pcb[1] + bf : -2.3, 0]) cube([11, 2.3 - bf, b0 + under + pcb[2] + 1.4]);
            translate([57.5, s ? pcb[1] - 0.01 : -bf - 0.01, 0]) cube([11, bf + 0.02, b0 + under]);
        }
        translate([pcb[0] + bf, pcb[1] / 2 - 5, 0]) {                            // the latch
            cube([1.6, 10, b0 + under + pcb[2] + 0.3]);
            hull() { translate([-0.9 - bf, 0, b0 + under + pcb[2] + 0.3]) cube([2.5 + bf, 10, 0.6]); translate([0, 0, b0 + under + pcb[2] + 2.5]) cube([1.6, 10, 0.5]); }
        }
    }
    for (x = [15, 45]) translate([x, pcb[1] / 2, 0]) { translate([0, 0, -1]) cylinder(d = m3, h = b0 + 2, $fn = 24); translate([0, 0, b0 - csk_h]) cylinder(d1 = m3, d2 = csk, h = csk_h + 0.01, $fn = 32); }
}
module ghost_board() translate([0, 0, b0 + under]) {
    cube(pcb);
    translate([-1.6, 6.03, pcb[2]]) cube([7.3, 9, 3.2]);                          // USB-C
    translate([-22, 4.6, pcb[2] - 1.8]) cube([20.4, 11.8, 7]);                    // its plug
    translate([5, 4, pcb[2]]) cube([44, 13, 3]);
    for (y = [1.61, pcb[1] - 1.61]) { translate([3.3, y - 1.27, -2.5]) cube([50.8, 2.54, 2.5]); for (k = [0 : 19]) translate([4.52 + 2.54 * k - 0.32, y - 0.32, -8.5]) cube([0.64, 0.64, 8]); }
}
module look_board() translate([0, 0, b0 + under]) {
    color([0.1, 0.1, 0.11]) cube(pcb);
    color("silver") { translate([-1.6, 6.03, pcb[2]]) cube([7.3, 9, 3.2]); translate([54.5, 4.5, pcb[2]]) cube([11, 12, 2.2]); }
    color([0.85, 0.83, 0.75]) for (x = [20.5, 35]) translate([x, 2.8, pcb[2]]) cube([4, 15.5, 2]);
    color([0.15, 0.15, 0.16]) for (y = [1.61, pcb[1] - 1.61]) translate([3.3, y - 1.27, -2.5]) cube([50.8, 2.54, 2.5]);
    color([0.8, 0.65, 0.2]) for (y = [1.61, pcb[1] - 1.61], k = [0 : 19]) translate([4.52 + 2.54 * k - 0.32, y - 0.32, -8.5]) cube([0.64, 0.64, 6]);
}

// --- outputs ---------------------------------------------------------------------------------------
O = [1, 0.5, 0.15];  Wh = [0.93, 0.93, 0.91];  Bl = [0.3, 0.5, 0.85];
if (part == "flat_base") flat_base();
else if (part == "flat_cradle") rotate([180, 0, 0]) flat_cradle();
else if (part == "eye_ring") translate([0, 0, -foot_z]) eye_ring();
else if (part == "eye_spacers") for (k = [0 : 2], n = [0 : 3]) translate([n * 8, k * 8, 0]) spacer([0.5, 1, 2][k]);
else if (part == "board_holder") board_holder();
else if (part == "flat_photo") rotate(pan) { color(Wh) flat_base(); on_flat(tilt) { color(O) flat_cradle(); look_cam(); } }
else if (part == "board_photo") { color(Wh) board_holder(); look_board(); }
else if (part == "eye_photo") { color(Wh) eye_ring(); in_eye() { look_cam(); screws(); } color([0.7, 0.85, 1, 0.3]) half_ball(); }
else if (part == "eye_exploded") { translate([0, 0, 80]) color([0.7, 0.85, 1, 0.3]) half_ball(); translate([0, 0, 28]) color(Wh) eye_ring(); in_eye() look_cam(); translate([0, 0, -14]) in_eye() screws(); }
else if (part == "eye_cut") rotate(-45) difference() { union() { color([0.7, 0.85, 1]) half_ball(); color(Wh) eye_ring(); in_eye() { look_cam(); screws(); } } rotate(45) translate([0, -100, -50]) cube(200); }
// checks: empty = right
else if (part == "check_flat") intersection() { flat_base(); on_flat(tilt) { flat_cradle(); ghost_cam(); } }
else if (part == "check_flat_cam") intersection() { translate([0, 0, -0.01]) flat_cradle(); ghost_cam(); }
else if (part == "check_eye") intersection() { union() { eye_ring(); half_ball(); } translate([0, 0, -0.02]) in_eye() ghost_cam(); }
else if (part == "check_eye_parts") intersection() { eye_ring(); half_ball(); }
else if (part == "check_board") intersection() { board_holder(); translate([0, 0, 0.02]) ghost_board(); }
else if (part == "check_inserts") difference() { for (x = [-1, 1], y = [-1, 1]) translate([x * cam_hole / 2, y * cam_hole / 2, foot_z]) { cylinder(d = ins2[0] + 1.6, h = ins2[1], $fn = 24); cylinder(d = tail[0], h = tail[1] + 1, $fn = 24); } intersection() { sphere(r = ball_d / 2 - ball_t - glue, $fn = 90); for (x = [-1, 1], y = [-1, 1]) scale([x, y, 1]) translate([relief_x[0], relief_y[0], 0]) cube(60); } }
else if (part == "echo") { echo(eye_front = eye_front, foot_z = foot_z, pocket_z = pocket_z, skin = sqrt(pow(ball_d / 2 - ball_t - glue, 2) - pow(ring_bore / 2, 2)) - pocket_z - (pocket_d - ring_bore) / 2, edge = sqrt(pow(ball_d / 2 - ball_t - glue, 2) - pow(ring_r, 2)) - foot_z); cube(0.01); }
