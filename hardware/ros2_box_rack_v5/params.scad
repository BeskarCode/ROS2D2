// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Caja ROS2 (rack): every measurement in one place.
// Axes: X width (the blades stack along it), Y depth, Z height. Origin: outer corner at the bottom,
// on the main face (x = 0: OLED, logo, push rod, switch, sensor cable slot) and the narrow front (y = 0).

// --- box ---------------------------------------------------------------------------------
W = 64;  D = 95;  H = 160;           // v4: 145 + 15 for the straight plugs under the Pi; +2 wide: the Pico board 2 mm off the face (micro-USB air) pushes the divider and the Pi
zs = H - 127;                        // what the main face's top-referenced features moved up from the first 127 mm version
wall = 2.5;  fit = 0.25;

// --- fasteners (same hardware as the first box) --------------------------------------------
insert_d = 4.0;  insert_h = 6;  ins25_d = 3.6;  ins25_h = 5.5;      // M3 and M2.5 heat-set inserts (hole d, depth)
  m3_clear = 3.4;  m3_head_d = 6.2;  m25_hole = 2.2;  mount_d = 4.3;  boss_d = 8;

// --- removable ears (ears.scad) ------------------------------------------------------------
ear_pocket_t = 2.0;                  // plate and pocket: 10 layers
ear_lug_t = 3.0;                     // the lug's thickness past the plate's edge (it also fills ear_e)
ear_fit = 0.15;                      // pocket round the plate, per side
ear_plate = [12, 16];                // across from the edge x along it
ear_screw_pitch = 8.6;  ear_screw_a = 6.5;   // its 2 countersunk M3 (heads 0.6 from the plate's ends, 3.4 from the edge)
ear_lug = 12;  ear_lug_hole = 7;     // the lug sticks out this far; its M4 hole (mount_d) this far out
ear_e = wall + fit + ear_fit;        // plate's edge to the box's edge: the front stops wall + fit short of the shell's side

// --- Pico carrier board: vertical blade, parts towards the main face (-X) ------------------
pico_w = 80;  pico_h = 90;  pcb_t = 1.6;
pico_gap = 16;                       // main face (inside) -> board: the Pico on its sockets (13) + 3 (v4: +2, room for the micro-USB plug without thinning the face)
pico_usb_clear = 30;                 // over its top edge: a straight micro-USB, rigid plug + its bend (set it to your cable's)
usb_plug = [6.5, 11, 11.7];          // straight plug's overmould: thick (X), wide (Y), its centre over the carrier (the Pico's receptacle)
usb_recess = 0;                      // v4: the face is not thinned over the plug any more (v3: 1, it left 0.1 mm under the logo's "OS")
pico_holes = [[3.5, 3.5], [76.5, 3.5], [3.5, 86.5], [76.5, 86.5]];
oled_rect = [44.85, 60, 72.15, 87.8];
oled_view = [58.5, 71];
oled_active = [22, 11];
oled_thick = 6;
oled_win = [40, 24];                 // inner opening (along Y x Z); the side by the push rod is cut back
oled_win_dz = 0;                     // v4: centred on the OLED (v3: 1, printed 1 mm too high)
sw1 = [38, 79];  sw1_h = 5;
rod_d = 4.6;  rod_bore = 5.2;  guide_od = 7.2;  guide_len = 4;  rod_flange = [7, 1.5];  rod_proud = 5;  rod_gap = 0.3;   // v4: rod_proud 5 (v3: 3, printed 1 mm under the face; it has to stand 1 mm proud)
pico_y_hi = 90;                      // y of the board's bx = 0 edge (bx grows towards -Y: reads left to right from outside)

// --- central divider: holds the Pi and the converter -----------------------------------------
div_x = [wall + pico_gap + pcb_t + 3.5, wall + pico_gap + pcb_t + 3.5 + 6.4];   // 0.5 behind the Pico board's leads (3); 6.4 thick for M3 inserts
div_pass = [0, 50, 13];              // cable pass at the bottom, under the Pi: y from, y to, height (v4: ends before the IMU's divider bosses, y 53)
div_pass_top = [0, 10, 20, 45];      // pass for the converter's wires, in front of the Pico board: y from, y to, z from / to over the converter's bottom

// --- Pi 4: blade on the divider, parts towards +X, jacks flush with the back ----------------------
pi_l = 85;  pi_w = 56;
pi_holes = [[3.5, 3.5], [61.5, 3.5], [3.5, 52.5], [61.5, 52.5]];   // (along Y from its front edge, along Z from its bottom edge)
standoff_pi = 4;
pi_fan_clear = 25;
pi_under = 30;                       // USB-C edge down: room under it for a STRAIGHT USB-C and a straight FPC micro-HDMI (no elbows)
usbc_straight = [9, 12.5, 26];       // straight USB-C plug to bare wires: thick (X), wide (Y), down from the Pi's edge with its bend - MEASURE yours
fpc_head = [6, 12, 16];              // the FPC kit's straight micro-HDMI head + where its ribbon turns: thick, wide, down
v4_dz = pi_under - 15;               // v4: everything placed by height over the Pi moves up by the extra room under it
pi_port_out = 3;
pi_usb_tab = 0.5;                    // extra per side on each USB-A hole, along the board edge: the shell's side tabs
// jacks on the back edge, measured from the USB-C edge: [kind, centre]; Pi 4 and Pi 5 swap Ethernet and USB
pi4_ports = [["usb", 9], ["usb", 27], ["rj45", 45.75]];
pi5_ports = [["rj45", 10.2], ["usb", 29.1], ["usb", 47]];
function port_half(k) = k == "usb" ? 6.75 + pi_usb_tab : 8;          // along the board edge
function port_tall(k) = k == "usb" ? 16 : 13.5;                       // out of the board face
pi_hdmi0 = 26;                       // micro-HDMI 0 on the bottom edge, from the front edge (Pi 4 and Pi 5)
conv_gap = 5;                        // Pi's top edge -> converter

// --- fan version of the shell (shell_fan): a 30 x 30 x 7 fan (LD3007MS, 5 V, docs/medidas ventilador.PNG) on the
// right side, over the Pi's SoC, screwed inside or outside. One round opening + its 4 screw holes + a slot for the
// wires when it goes outside (they come in through the opening's edge, under the fan's frame).
fan_size = 30;  fan_t = 7;  fan_pitch = 24;  fan_hole_d = m3_clear;   // M3 + nut (its own holes are 3.5)
fan_open_d = 28;                     // 1.3 of wall left between the opening and each screw hole
fan_slot_w = 3.5;  fan_slot_out = 17;   // wire slot: width, and how far from the centre it reaches (the fan's edge is at 15)
fan_soc = [28, 32];                  // Pi 4 SoC centre on the board (along its length from the SD end, from the USB-C edge); 1 mm forward: room for the IMU bracket behind
function fan_c() = [pi_y0() + fan_soc[0], pi_z0() + fan_soc[1]];   // (Y, Z) on the right side
fan_band_keep = 2;                   // the Pi-side vent slots within this of the fan's square go

// --- back: one window for both Pis, closed by a swappable frame (frame_pi4 / frame_pi5) -------------
marco_t = 2;  marco_lip = 3.5;  marco_fit = 0.25;  marco_rim = 1.5;     // flange outside; rim of the plug around the jacks

// --- converter (RCNUN 63.7 x 57.6 x 22) on edge under the Pi -----------------------------------
conv = [22, 57.6, 63.7];             // X (thickness) x Y x Z (ears top and bottom)
conv_y = 27.5;                       // its front face (cable gland): 25 mm to the front for the XT60, the switch and their wires (max 27.9: the frame's top screw boss behind it)
conv_holes = [[26.3, 4.85], [26.3, 58.85]];  // ear holes on one line: (Y from its front face = cable side, Z from its bottom) - RCNUN drawing, checked by the user
conv_ear_t = 1.6;
conv_wires = 15;

// --- the narrow front (y = 0), fixed to the base, Pi side over the Pi: male XT60 and the KCD1 switch -----------
// Their modules are written on the main face's frame (depth along +X, c = (Y, Z)) and placed with on_front(),
// which turns main (x, y, z) into front (X = z, Y = x, Z = y): c on the front is (X, Z).
// male XT60 panel plug (drawing in cajaROS2/conector xt60 macho.PNG): its front lip goes through the wall, the
// flange sits inside against the wall, 2 M3 screws from outside into the nuts in its flange. No inserts.
xt60_lip = [8.3, 15.5];  xt60_lip_l = 3;     // front lip (Z x Y) through the wall, length in front of the flange
xt60_flange = [12.1, 27.1];  xt60_flange_t = 4.1;   // flange inside (Z x Y), thickness
xt60_depth = 16.7;                   // front of the lip to the end of the pins
xt60_hole_pitch = 20.5;  xt60_hole_d = m3_clear;  xt60_cut_fit = 0.3;
xt60_c = [38, 88 + v4_dz];                   // centre on the front (X, Z): flange 12.1 along X, 27.1 along Z, over the Pi (top 73.5), under the converter's wires (Z 102.5)
xt60_wires = 11;                     // behind its pins, before the wires turn (the converter is 25 mm behind the front)
sw_cut = [19.2, 13];  sw_panel_t = 2;  sw_depth = 20;  sw_wires = 4.8;      // cut (along Z, along X on the front); wires bend right behind it
sw_terminals = 10;                   // v4: behind the body, the real terminals with crimped wires before they bend (the v3 clash)
// v4: on the Pico side, over the Pico board and under the main face's top tabs: nothing behind it (on the Pi side its
// terminals met the converter, which cannot go further back: the frame's top screw is behind it)
function sw_c() = [12, pico_ztop() + 11.5];  // centre on the front (X, Z)
function fm(c) = [c[1], c[0]];       // a front (X, Z) centre in the main face's frame (Y, Z)
module on_front() multmatrix([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1]]) children();
front_vent = [[div_x[1] + 4, 46], [pi_z0(), pi_z0() + pi_w - 2]];      // x range, z range: in front of the Pi, clear of the ear sites by x = W
usb_notch = [8, 14];  usb_notch_c = [17, pico_ztop() + pico_usb_clear - 7];          // micro-USB out the back (X, Z), between the top tabs (x <= 12.5) and the divider (21.6)

// --- logo (main face) -------------------------------------------------------------------------
logo_w = 80;  logo_h = 13.4;  logo_zc = pico_ztop() + pico_usb_clear / 2;      // in the band over the board, under the roof
logo_depth = 0.6;  logo_depth_mono = 1.0;
logo_colours = ["navy", "blue", "grey"];
LOGO_DIR = "logo/";
LOGO_SVG_W = 92;                     // the SVGs are drawn 92 mm wide for the first box: scaled to logo_w here

// --- light pipes (LED face: tubes + lenses) ---------------------------------------
// the Pico board's LEDs (bx, by on the board, from r2_pico_carrier.kicad_pcb): one per sensor connector + power;
// then the Pico's own LED (from the user's drawing cajaROS2/pico2.PNG, +-0.5): on the Pico, 12 mm over the board's
// face (socket 8.5 + header 2.5 + PCB 1), so close to the face that it needs no tube, only the lens and its bore
// [name, bx, by, base over the board's face (0 if left out)]
pico_leds = [["VL1", 72.6, 12], ["VL2", 72.6, 24], ["VL3", 72.6, 39], ["VL4", 72.6, 51],
             ["US1", 21, 12], ["US2", 21, 22], ["US3", 21, 32], ["US4", 21, 42], ["US5", 21, 52],
             ["PWR", 40.8, 59.5], ["PICO", 34.5, 6.8, 12]];
function led_base(l) = len(l) > 3 ? l[3] : 0;
function led_tube(l) = led_base(l) == 0;          // a tube only for the LEDs on the board itself
led_h = 0.8;                         // 0603 LED height, the datasheet's highest
led_air = 0.7;                       // air between a tube's end and its LED (nominal), board resting on the columns' ends
// the light: a dark tube printed with the face from each hole to its LED, a thin translucent lens outside
lp_bore = 3.4;  lp_tube_od = 5;      // tube: bore, outer d (2 perimeters)
lp_tip_bore = 2.6;  lp_tip_od = 3.8; // its last 5 mm, among the board's low parts (nothing but the LED within led_well_d)
lp_lens_d = 4.4;  lp_lens_t = 0.8;  lp_lens_fit = 0.15;  // lens disc: flush with the face in its recess (4.4: a whole ring fits beside the VL plugs; 0.25 of play left it loose)
lp_stem_d = 3.1;  lp_stem_l = 1.5;   // its stem, in the tube's bore with 0.15 of play (glue a drop if loose)
lp_lens_n = len(pico_leds) + 2;     // 11 + 2 spares on the plate
lp_chamfer = 0.4;                    // 45 deg chamfer round each recess's mouth: no elephant's foot, the lens drops in
lp_hole = lp_lens_d + 2 * lp_lens_fit;   // the lens recess on the outside: the dot seen from outside
lp_land = 0.6;                       // whole face left round each chamfer: the bays stop here, the recess is closed all round
function lp_ring_d() = lp_hole + 2 * lp_chamfer + 2 * lp_land;
// cone version ($lp_cone = true): the recess floor is a 45 deg cone down to the bore, so the face prints
// face down with no flat overhang round each bore; its lenses carry the same cone (lp_cone_fit of play on the diameter)
$lp_cone = false;
lp_cone_fit = 0.1;
logo_zc_led = logo_zc;               // the same place on the LED face
led_well_d = 4;                      // nothing but the LED within this circle round it (board ghost)

// --- bays: an opening in the main face over each group of connectors (Dupont plugged in from outside) --------
// mated Dupont housings on the board (bx0, by0, bx1, by1): 1x4 (US) and 1x6 (VL, EXP), 2.54 pitch, rows along bx
dupont_rows = concat([for (y = [12, 22, 32, 42, 52]) [1.73, y - 1.27, 11.89, y + 1.27]],
                     [for (y = [12, 24, 39, 51]) [53.73, y - 1.27, 68.97, y + 1.27]],
                     [[26.23, 67.73, 41.47, 70.27]]);
dupont_top = 2.5 + 14;               // header plastic + housing: a mated plug ends here over the board (flush with the face)
pinch = 2.5;                         // free on both long sides of each housing, for the fingers
// the bays on the board (name, bx0, by0, bx1, by1), minus the keep-outs (columns, lenses, rod guide, OLED window + tunnel)
pico_bays = [["US", -2, 8, 19, 56.5], ["VL", 52, 6, 72, 55], ["EXP", 24.5, 62.6, 43, 74]];
bay_keep = 0.4;  bay_r = 1.5;
// blanks for the unused connectors (blanks.scad): one per Dupont row above, same order
blank_names = ["US1", "US2", "US3", "US4", "US5", "VL1", "VL2", "VL3", "VL4", "EXP"];
blank_bays = [0, 0, 0, 0, 0, 1, 1, 1, 1, 2];   // which of pico_bays each one sits in
blank_fit = 0.2;                     // round the plate, per side (0.4 seam between two blanks)
blank_pin_d = 1.3;  blank_pin_depth = 7;   // holes for the 0.64 square pins (1.0 did not go in): tighter if they fall out, wider if too hard
blank_pin_lead = 0.4;                // 45 deg lead-in at each hole's mouth
blank_air = 0.3;                     // stem's end to the header's plastic
blank_notch = 0.8;                   // 45 deg chamfer on one edge, outside: room for a nail to pull it out

// --- derived ------------------------------------------------------------------------------------
function pico_x() = wall + pico_gap;                       // board's component face
function pico_ztop() = H - wall - pico_usb_clear;
function pico_zbot() = pico_ztop() - pico_h;
function pico2world(bx, by) = [pico_x(), pico_y_hi - bx, pico_ztop() - by];
function oled_view_center() = [pico_y_hi - oled_view[0], pico_ztop() - oled_view[1]];   // (Y, Z) on the main face
function pi_x_pcb() = div_x[1] + standoff_pi;              // the Pi's solder face
function pi_y0() = D - pi_port_out - pi_l;
function pi_z0() = wall + pi_under;                         // low: the converter's heat goes up, away from it
function conv_p0() = [div_x[1], conv_y, H - wall - conv[2] - 0.3];   // high, under the roof
function pi_xp() = pi_x_pcb() + pcb_t;                       // the Pi's parts face
// the back window: all the jacks of both Pis + margin + the plug's rim  ([x0, z0, x1, z1])
function marco_win() = [pi_xp() - 0.5 - marco_rim, pi_z0() + 1.75 - 0.5 - marco_rim,
                        pi_xp() + 16 + 0.5 + marco_rim, pi_z0() + 54.25 + 0.5 + marco_rim];
function marco_screws() = let(w = marco_win(), xc = (w[0] + w[2]) / 2) [[xc, w[1] - 6], [xc, w[3] + 5]];   // (X, Z)

// --- HDMI panel jack on the back, Pico side, under the Pico board (cable from the Pi's HDMI 0) - MEASURE
hdmi_body = [16, 7];  hdmi_depth = 13;  hdmi_flange = [36, 12];  hdmi_pitch = 29;  hdmi_flange_t = 1;
hdmi_c = [54.5, 110 + v4_dz];                // centre on the back (X, Z): beside the converter, between the frame and the roof
hdmi_turn = true;                    // turned 90 deg: its 16 mm along Z, the screws one over the other
// a point given unturned around hdmi_c, where it ends up; and the module that turns geometry the same way
function hdmi_rot(p) = hdmi_turn ? [hdmi_c[0] + (p[1] - hdmi_c[1]), hdmi_c[1] - (p[0] - hdmi_c[0])] : p;
module hdmi_turned() if (hdmi_turn) translate([hdmi_c[0], 0, hdmi_c[1]]) rotate([0, 90, 0]) translate([-hdmi_c[0], 0, -hdmi_c[1]]) children(); else children();

// --- LED face without AMS: deeper pockets, the logo and the names printed apart and pressed in -----------
na_depth = 1.4;                      // pocket and inlay thickness, 7 layers (the wall is 2.5: 1.1 mm stays behind)
na_fit = 0.3;                        // the pockets grow this much per side (0.1 was too tight: nothing went in)
na_shrink = 0.1;                     // each inlay shrinks this much per side: a seam between two colours
na_bold = 0.15;                      // the names grow this much per side: strokes ~0.8 mm, printable alone

// --- battery meter (Supnova and its clones: 61 x 33 bezel) in the main face, centred under the OLED ---------
// Window and clip lips as in Ruudjo_design's case (thingiverse.com/thing:6961336, CC BY-SA). It goes in from outside
// and its two clips, one on each short side, hook behind the face, thinned there.
meter_win = [58.3, 28.1];            // window (Y x Z)
meter_bezel = [61, 33];              // outside, the largest
meter_depth = 20;                    // behind the face's outer side - MEASURE yours, with its wires
meter_c = [D / 2, 20.5];             // centre on the main face (Y, Z)
meter_lip = 1.25;                    // face left under each clip
meter_clip = [4, 12];                // thinned past each short side of the window (Y), and how tall (Z)
wall_tab_y = [8, 81.7];              // the main face's bottom tabs (the second was at 58: it is in the window's way)

// --- cradle (cradle.scad): a base screwed to the droid's chassis, the box drops in standing --------------------
// Frame round the box's footprint (W x D), 4 walls cradle_h high over the box's floor plane (z = 0), a ledge under
// the box's edge (open centre), centring ribs on the walls, snap tabs into the lower ear pockets (those ears off), M3
// inserts from below (screws up through the chassis).
cradle_h = 25;                       // walls over the box's floor plane
cradle_t = 3;                        // wall
cradle_gap = 0.4;                    // free play per side round the box, without the ribs
cradle_rib_w = 2;  cradle_rib_in = 0;     // ribs: width, and how far they reach into the box's outline (0 = flush: at 0.2 / 0.3 the printed box did not go in)
cradle_ledge = 6;  cradle_floor_t = 3;    // ledge under the box's edge (inwards from the box's outline), its thickness
cradle_chamfer = 2;                  // 45 deg lead-in on the walls' inner top edge
cradle_corner_r = 1.5;               // relief in the inner corners (the box's edge never bottoms there)
cradle_boss_d = 9;  cradle_boss_h = 7;   // screw bosses past the front and the back only (never past the sides); height from the chassis
cradle_boss_off = 3;                 // boss centre this far out of the front / back wall's outer face
cradle_pilot = 2;                    // drill template: pilot holes to mark the centres (the M3 inserts go IN THE CHASSIS)
// ribs: [wall, position along it] (front/back: x; sides: y), clear of the tabs and of the back's low stretch
cradle_ribs = [["front", 7], ["front", 60], ["back", 24], ["back", 45], ["left", 8], ["left", 87],   // left: past both ends of the meter's opening
              
               ["right", D / 3], ["right", 2 * D / 3]];
// snap tabs: cut free in the wall over a lower ear pocket (that ear off), hanging from the top, a tooth into the pocket
cradle_tab_t = 1.6;  cradle_tab_slot = 0.8;  cradle_tab_m = 0.5;   // thickness, slots round it, margin inside the pocket's width
cradle_tooth = 1.5;  cradle_tooth_h = 6;   // how far the tooth reaches into the box's outline (the pocket is 2.05), its height
cradle_tab_top = 3;                  // the tab hangs from this far under the wall's top
cradle_pull = 4;                     // lip outside the tab's free end, to pull it open with a finger
// the back under the Pi's jacks: the frame's flange (with the disc round its lower screw) reaches z 21.75, 2 mm proud
cradle_back_h = 18;                  // the back wall's height under the frame
cradle_back_m = 3;                   // that low stretch: the flange's width + this each side
cradle_plug_m = 1.5;                 // a plug's overmould past its jack, per side
cradle_tooth_release = 35;           // the tooth's underside, degrees up from flat: a firm pull lets the box out (0 = locked)
cradle_meter_m = 2;  cradle_meter_z = 2;   // the left wall is open in front of the battery meter: this past its bezel, from this height up
cradle_tie_w = 1.2;                  // 2 breakaway ties per tab from the floor (print orientation): cut them after printing
