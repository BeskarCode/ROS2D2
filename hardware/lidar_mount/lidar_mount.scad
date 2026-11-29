// ROS2D2 - RPLIDAR C1 tilt mount, built on the real lidar base (baselidar.stl).
// The lidar hangs upside down under the base. Two ears on the base and the two wings of a U
// (screwed to the droid) each have an arc slot; one M4 bolt + wing nut per side runs through both
// slots, so the lidar tilts around the middle of the ears (the long slots allow far more than the
// lidar can turn before it touches the droid).
//
//   openscad -o lidar-base.stl -D 'part="base"' lidar_mount.scad
//   openscad -o lidar-u.stl    -D 'part="u"'    lidar_mount.scad
//   openscad -o lidar-mount-assembled.stl -D 'part="mount"' lidar_mount.scad
//   openscad -o lidar-hanger.stl      -D 'part="hanger"' -D snap=false lidar_mount.scad
//   openscad -o lidar-hanger-snap-medium.stl -D 'part="hanger"' lidar_mount.scad   (soft: -D T_T=1.8 -D HOOK_D=1.2,
//                                                  hard: -D T_T=3.0 -D HOOK_D=3.0 -D H_LIP=18)
//   openscad -o assembly.png   -D 'part="assembly"' -D tilt=-20 lidar_mount.scad
//
// Units: mm. X = bolt axis (left-right), Y = towards the droid (+), Z = up.

part = "assembly";      // "base", "u", "hanger" (in print orientation), "mount" (base + U, no lidar, no bolts),
                        // "mount_base" / "mount_u" / "mount_hanger" (each alone, in the mount's position),
                        // "assembly"; checks (empty when fine): "check_hanger_u" (hanger vs U, web in),
                        // "check_hanger_tilt" (hanger vs the tilted base and lidar), "check_hanger_screws" (the M3
                        // heads reach their seats from the front); "check_hanger_lift"
                        // (the U lifted 1 mm: NOT empty with snap = true, the tooth holds it)
tilt = 0;               // assembly and check_hanger_tilt: degrees, + = the lidar's front goes up, - = down
with_hanger = false;    // assembly: hang the U on the hanger
u_lift = 0;             // assembly: the U, lidar and base this much higher (to show them going in)
snap = true;            // hanger: true = a tongue snaps over the U (lidar-hanger-snap-*.stl), false = the U
                        // just sits in the slot by its weight (lidar-hanger.stl)

// ---------- the real base (baselidar.stl: 56.35 x 55.15 x 1.55, 4 x M2.5 at 43 x 43) ----------
BASE_W = 56.349;  BASE_D = 55.146;  BASE_T = 1.549;
CX = BASE_W / 2;  CY = BASE_D / 2;

// ---------- joint ----------
EAR_T    = 4;       // ear and wing thickness (X)
EAR_HALF = 16;      // half width of ears and wings (Y)
EAR_H    = 36;      // ear height above the plate
PC_Z     = BASE_T + 17;   // tilt centre: middle of the ears
SLOT_R   = 11;      // arc slot radius around the tilt centre
SLOT_W   = 4.4;     // M4 + play
SLOT_A_U   = 75;    // degrees each slot runs from the top towards the U's web
SLOT_A_OUT = 50;    // degrees each slot runs from the top away from the web
GAP      = 0.3;     // between an ear and its wing
GUSSET   = 5;       // stiffening fillet at the root of each ear (inside)

// ---------- U ----------
STANDOFF = 25;      // from the base's back edge to the U's web (lidar clears the droid down to about -30)
SLOT_SHIFT = 0;     // the wings' arc slot this much nearer the web, the U as long as before (its wings
                    // reach this much further out in front): lidar-u-short-near is STANDOFF=5 SLOT_SHIFT=10,
                    // the short U's size with the lidar 1 cm nearer the droid
WEB_T    = 4;
M3       = 3.4;     // droid screws, countersunk
M3_HEAD  = 6.5;
M3_PITCH = 30;

YWEB = BASE_D + STANDOFF;          // inner face of the U's web
XW_L = -GAP - EAR_T;               // left wing, outer face
XW_R = BASE_W + GAP;               // right wing, inner face

$fn = 96;

// a 2D shape in (Y, Z) extruded EAR_T along X, starting at x
module side(x) { translate([x, 0, 0]) rotate([90, 0, 90]) linear_extrude(EAR_T) children(); }

module arc_slot() {   // around (CY, PC_Z), straight above at 0 degrees, SLOT_A_U towards the web, SLOT_A_OUT away
    for (a = [90 - SLOT_A_U : 1 : 90 + SLOT_A_OUT - 1])
        hull() for (b = [a, a + 1])
            translate([CY + SLOT_R * cos(b), PC_Z + SLOT_R * sin(b)]) circle(d = SLOT_W, $fn = 24);
}

module ear_2d() {
    difference() {
        hull() {
            translate([CY - EAR_HALF, BASE_T - 0.01]) square([2 * EAR_HALF, 0.01]);
            translate([CY, BASE_T + EAR_H - EAR_HALF]) circle(r = EAR_HALF);
        }
        arc_slot();
    }
}

module base() {
    // the real base, rebuilt from its own outline: baselidar.stl has 8 non-manifold edges (at the
    // right-hand holes) that CGAL refuses, and its top only wobbles 0.06 mm, so outline + thickness is it
    linear_extrude(BASE_T) projection() import("baselidar.stl", convexity = 4);
    // the ears sink 0.2 into the plate so they fuse with it
    translate([0, 0, -0.2]) {
        side(0) translate([0, 0.2]) ear_2d();
        side(BASE_W - EAR_T) translate([0, 0.2]) ear_2d();
    }
    // fillets on the inside of each ear's root (clear of the lidar's corner screws)
    for (x = [EAR_T, BASE_W - EAR_T])
        translate([x, CY - EAR_HALF + 2, BASE_T - 0.2])
            rotate([-90, 0, 0]) linear_extrude(2 * EAR_HALF - 4)
                polygon(x < CX ? [[0, 0], [GUSSET, 0], [0, -GUSSET]] : [[0, 0], [-GUSSET, 0], [0, -GUSSET]]);
}

module wing_2d() {
    difference() {
        hull() {
            translate([CY - SLOT_SHIFT, PC_Z]) circle(r = EAR_HALF);
            translate([YWEB, PC_Z - EAR_HALF]) square([0.01, 2 * EAR_HALF]);
        }
        arc_slot();
    }
}

module u() {
    side(XW_L) wing_2d();
    side(XW_R) wing_2d();
    // web against the droid, two countersunk M3 (heads inside the U)
    difference() {
        translate([XW_L, YWEB - 0.01, PC_Z - EAR_HALF]) cube([XW_R + EAR_T - XW_L, WEB_T, 2 * EAR_HALF]);
        for (s = [-1, 1]) translate([CX + s * M3_PITCH / 2, 0, PC_Z]) rotate([-90, 0, 0]) {
            translate([0, 0, YWEB - 1]) cylinder(d = M3, h = WEB_T + 2, $fn = 32);
            translate([0, 0, YWEB - 0.02]) cylinder(d1 = M3_HEAD, d2 = M3, h = (M3_HEAD - M3) / 2, $fn = 32);
        }
    }
}

// ---------- hanger (optional): screwed to the droid instead of the U, the U drops into it ----------
// A slot open at the top, just the U's web thick; the web goes down into it and a tongue in the
// front wall snaps over the web's top edge. To take the lidar off: push the tongue forward by its
// grip and lift the U. Two versions: snap = true, a low front wall and ends (the U goes in easily)
// and the tongue; snap = false, no tongue, the front wall as high as the web (holes in it for the
// screwdriver) and the U sits in the slot by its weight. The U is the same part, still with its own M3 holes, so it can also be
// screwed straight to the droid as before.
H_FIT    = 0.15;    // play each side of the web (thickness and length)
H_BACK   = 4;       // plate against the droid
H_FRONT  = 3;       // front wall
H_FLOOR  = 3;       // the web stands on it
H_SIDE   = 3;       // end walls: the web cannot slide left or right
H_WING   = 0.6;     // front wall to each wing of the U
H_ACCESS = 8.5;     // plain: holes in the full front wall for the screwdriver (and the M3 head);
                    // snap: notches this wide down from the low wall's top, the M3 heads hit it
H_LIP    = 14;      // snap: front wall and ends only this high above the floor (below the M3 screws),
                    // easier to put the U in; only the tongue goes up past the web
T_W      = 10;      // tongue width
T_T      = 2.4;     // tongue thickness (its spring)
T_SLIT   = 1;       // cut around the tongue
HOOK_D   = 1.6;     // how far the tongue's tooth reaches over the web (from the slot's front face)
HOOK_UP  = 0.3;     // tooth's holding face above the web's top edge
HOOK_H   = 3;       // tooth's ramp, which the web pushes aside going in
GRIP     = 7;       // grip at the top of the tongue, to push it forward with a finger (3 was too short)

WEB_X0 = XW_L;  WEB_X1 = XW_R + EAR_T;           // the U's web, in the mount's place
WEB_Z0 = PC_Z - EAR_HALF;  WEB_Z1 = PC_Z + EAR_HALF;
SL_Y0 = YWEB - H_FIT;  SL_Y1 = YWEB + WEB_T + H_FIT;    // the slot
H_X0 = WEB_X0 - H_FIT - H_SIDE;  H_X1 = WEB_X1 + H_FIT + H_SIDE;
H_Z0 = WEB_Z0 - H_FLOOR;
// every wall this high (the web's top, or above the tongue's tooth): printed upside down, flat on the bed
H_TOP = snap ? WEB_Z1 + HOOK_UP + HOOK_H + 1 : WEB_Z1;
FW_X0 = WEB_X0 + EAR_T + H_WING;  FW_X1 = WEB_X1 - EAR_T - H_WING;   // front wall, between the wings
FW_Y0 = SL_Y0 - H_FRONT;
W_TOP = snap ? WEB_Z0 + H_LIP : H_TOP;            // top of the front wall and the ends

module hanger() {
    difference() {
        union() {
            translate([H_X0, SL_Y1, H_Z0]) cube([H_X1 - H_X0, H_BACK, H_TOP - H_Z0]);              // back
            translate([H_X0, FW_Y0, H_Z0]) cube([H_X1 - H_X0, SL_Y1 - FW_Y0 + 0.01, H_FLOOR]);   // floor
            for (x = [H_X0, H_X1 - H_SIDE])                                                       // ends
                translate([x, FW_Y0, H_Z0]) cube([H_SIDE, SL_Y1 - FW_Y0 + 0.01, W_TOP - H_Z0]);
            translate([FW_X0, FW_Y0, H_Z0]) cube([FW_X1 - FW_X0, H_FRONT + 0.01, W_TOP - H_Z0]); // front
        }
        // the tongue is cut free on three sides, so it bends at the floor
        if (snap) translate([CX - T_W / 2 - T_SLIT, FW_Y0 - 1, H_Z0 + H_FLOOR]) cube([T_W + 2 * T_SLIT, H_FRONT + 1.01, H_TOP]);
        // the droid's 2 x M3 (the U's own places), heads sunk flush on the slot side, and the
        // holes in front for the screwdriver
        for (s = [-1, 1]) translate([CX + s * M3_PITCH / 2, 0, PC_Z]) rotate([-90, 0, 0]) {
            translate([0, 0, SL_Y1 - 1]) cylinder(d = M3, h = H_BACK + 2, $fn = 32);
            translate([0, 0, SL_Y1 - 0.02]) cylinder(d1 = M3_HEAD, d2 = M3, h = (M3_HEAD - M3) / 2, $fn = 32);
            if (!snap) translate([0, 0, FW_Y0 - 1]) cylinder(d = H_ACCESS, h = H_FRONT + 2, $fn = 48);
            // snap: the low front wall stops just under the screws, a U-shaped notch lets head and screwdriver through
            else translate([0, 0, FW_Y0 - 1]) hull() {
                cylinder(d = H_ACCESS, h = H_FRONT + 2, $fn = 48);
                translate([-H_ACCESS / 2, -H_ACCESS, 0]) cube([H_ACCESS, 1, H_FRONT + 2]);
            }
        }
    }
    // the tongue: thinner than the wall (its outer face set back), the tooth on its inner face
    if (snap) {
    translate([CX - T_W / 2, SL_Y0 - T_T, H_Z0]) cube([T_W, T_T, H_TOP - H_Z0]);
    translate([CX - T_W / 2, 0, 0]) rotate([90, 0, 90]) linear_extrude(T_W)
        polygon([[SL_Y0 - 0.01, WEB_Z1 + HOOK_UP], [SL_Y0 + HOOK_D, WEB_Z1 + HOOK_UP],
                 [SL_Y0 - 0.01, WEB_Z1 + HOOK_UP + HOOK_H]]);
    // the grip, sticking out forward at the top
    translate([CX - T_W / 2, SL_Y0 - T_T - GRIP, H_TOP - 2]) cube([T_W, GRIP + 0.01, 2]);
    }
}

// rough RPLIDAR C1 (55.6 x 55.6 x 41.3), upside down under the base, for the assembly only
module lidar() {
    color("gray", 0.35) translate([CX, CY, 0]) {
        translate([-27.8, -27.8, -26]) cube([55.6, 55.6, 26]);
        translate([0, 0, -41.3]) cylinder(r = 25, h = 15.3);
    }
}
module bolts() {
    color("silver") for (x = [XW_L - 3, XW_R + EAR_T + 3])
        translate([x < CX ? x : x - (2 * EAR_T + 6 + GAP), CY, PC_Z + SLOT_R]) rotate([0, 90, 0])
            cylinder(d = 4, h = 2 * EAR_T + 6 + GAP, $fn = 24);
}

if (part == "base") base();
else if (part == "u") translate([0, 0, YWEB + WEB_T]) rotate([-90, 0, 0]) u();   // web on the bed
else if (part == "mount_base") translate([0, CY, PC_Z]) rotate([-tilt, 0, 0]) translate([0, -CY, -PC_Z]) base();
else if (part == "mount_u") u();
else if (part == "hanger") translate([0, 0, H_TOP]) rotate([180, 0, 0]) hanger();     // upside down, on its top
                                        // (snap: supports under the low front wall and ends)
else if (part == "mount_hanger") color("orange") hanger();
else if (part == "check_hanger_u") intersection() { hanger(); translate([0, 0, 0.02]) u(); }   // resting on the floor is not a clash
else if (part == "check_hanger_screws")   // each M3 head (and the screwdriver) going in from the front to its seat
    intersection() { hanger(); for (sx = [-1, 1]) translate([CX + sx * M3_PITCH / 2, FW_Y0 - 10, PC_Z]) rotate([-90, 0, 0])
        cylinder(d = M3_HEAD, h = SL_Y1 - FW_Y0 + 10 - 0.05, $fn = 32); }
else if (part == "check_hanger_lift")     // the U lifted 1 mm: the snap's tooth holds it (not empty)
    intersection() { hanger(); translate([0, 0, HOOK_UP + 0.7]) u(); }
else if (part == "check_hanger_tilt")
    intersection() { hanger(); translate([0, CY, PC_Z]) rotate([-tilt, 0, 0]) translate([0, -CY, -PC_Z]) { base(); lidar(); } }
else if (part == "mount") { translate([0, CY, PC_Z]) rotate([-tilt, 0, 0]) translate([0, -CY, -PC_Z]) base(); u(); }
else {
    translate([0, 0, u_lift]) {
        color("limegreen") translate([0, CY, PC_Z]) rotate([-tilt, 0, 0]) translate([0, -CY, -PC_Z]) { base(); lidar(); }
        color("royalblue") u();
        bolts();
    }
    if (with_hanger) color("orange") hanger();
}
