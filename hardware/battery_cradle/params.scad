// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Battery cradle: every measurement in one place. The battery lies in [0, bat[0]] x [0, bat[1]], z = 0 its bottom face.
bat = [130, 60];                     // the battery's footprint (lying), long x short
bat_h = 15;                          // the walls over the battery's bottom face
bat_gap = 0.3;                       // play per side (no ribs: the walls hold it) - tune with the test ring
bat_t = 3;                           // wall
bat_floor_t = 3;  bat_ledge = 6;     // the ledge under the battery's edge (open middle), its thickness
bat_chamfer = 1.5;                   // 45 deg lead-in on the inner top edge
bat_corner_r = 1.5;                  // relief in the inner corners
bat_notch_w = 20;  bat_notch_z = 6;  // finger notches in the long walls (centred): width, their bottom over z = 0
m3_clear = 3.4;                      // the M3 screws go through the cradle into heat-set inserts IN THE CHASSIS
chassis_insert_d = 4.0;              // the hole to drill in the chassis for those inserts (drill template)
bat_boss_d = 9;  bat_boss_h = 7;     // screw bosses, only past the short ends (nothing past the long sides); height from the chassis
bat_boss_off = 3;                    // boss centre this far out of the end wall's outer face
bat_ring_h = 5;                      // the test ring: the whole outline, this high over the battery's bottom
