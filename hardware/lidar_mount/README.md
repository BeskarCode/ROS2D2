# RPLIDAR C1 tilt mount

*En castellano: [README_es.md](README_es.md)*

The STLs are also on Thingiverse: <https://www.thingiverse.com/thing:7442514> (all the ROS2D2 parts: [ROS2D2 collection](https://www.thingiverse.com/Magodcito/collections/44491354/things)).

A mount for the RPLIDAR C1, hanging upside down from the droid, with an adjustable tilt to level
the lidar's scan or aim it a little at the floor.

Where it goes on the author's R2: under the skirt, on top of the front leg.

<img src="../../media/lidar-position.jpg" alt="The lidar on R2: under the skirt, on top of the front leg" width="300">

![The lidar mount: the two parts, assembled, and at +45° and -30°](renders/lidar_mount.png)

Two printed parts:

| File | Part | Print |
|---|---|---|
| `lidar-base.stl` | The lidar base (the C1's 4 x M2.5 holes, 43 x 43 mm) with two ears on top, each with a long arc slot | Plate on the bed, ears up |
| `lidar-u.stl` | The U: its web screws to the droid (2 x M3 countersunk, 30 mm apart), its wings, also slotted, go outside the ears. 72.6 mm long | Web on the bed, already oriented |
| `lidar-u-short.stl` | The same U, 1 cm shorter (62.6 mm), for where the long one does not fit (inside the skirt) | Web on the bed, already oriented |
| `lidar-u-short-near.stl` | The short U's size (62.6 mm), with the wings' slot 1 cm nearer the web: the lidar sits 1 cm nearer the droid | Web on the bed, already oriented |

Pick one of the U's:

| U | Length | Tilts up | Tilts down (front to the floor) |
|---|---|---|---|
| `lidar-u.stl` | 72.6 mm (stands 25 mm off the base) | 45° and more | about 27° |
| `lidar-u-short.stl` | 62.6 mm (stands 15 mm off the base) | 45° and more | about 14° |
| `lidar-u-short-near.stl` | 62.6 mm (stands 5 mm off the base) | 45° and more | about 12° screwed on; about 8° on the near hanger (4° on the others) |

The slots (4.4 mm wide, for the M4) run 125° around the pivot, 75° of it towards the U, so they
are not what stops the tilt. Tilting the front down swings the bottom of the (upside down) lidar
towards the U's web and the droid; with the short U it touches sooner. To level the lidar, or aim it a little at the floor, either is enough.

One M4 bolt with a wing nut on each side goes through the slot of the ear and the slot of the
wing: loosen, set the angle, tighten.

## Assembly

1. Screw the U to the droid first (the M3 heads sit inside the U; with the base in place you
   cannot reach them).
2. Screw the lidar under the base, upside down.
3. Put the base between the wings and fit the two M4 bolts and wing nuts.

Hardware: 4 x M2.5 for the lidar, 2 x M3 countersunk for the droid, 2 x M4 x ~16 mm with wing nuts.

## Hanging it instead of screwing it (optional)

![The hanger: plain and with the snap, the U going in, hung](renders/lidar_hanger.png)

To take the lidar off without a screwdriver, screw a **hanger** to the droid in the U's place (the
same 2 x M3, 30 mm apart) and drop the U into it. The U and the base are the same parts as above:
the U keeps its own M3 holes, so it can still be screwed straight to the droid instead.

The hanger is a slot open at the top, as thick as the U's web plus 0.15 mm each side: the web goes
down into it and stands on its floor, and the back, the front wall and the two ends keep it from
moving. Two versions, to try which one goes better:

| File | Hanger | Print |
|---|---|---|
| `lidar-hanger.stl` | Plain: the front wall as high as the web, with two 8.5 mm holes in front of the M3 screws for the screwdriver. The U stays in by its weight and lifts straight out | Upside down (its top on the bed), already oriented; no supports |
| `lidar-hanger-near.stl`, `lidar-hanger-near-snap.stl` | For `lidar-u-short-near.stl`: plain and with the snap, the front wall and the tongue 1.5 mm thick (3 mm on the others) so the lidar, that much nearer, can still tilt about 8° down; the tongue is 20 mm wide (10) for about the same click. They also take the other U's | As the others |
| `lidar-hanger-snap-soft.stl`, `-medium.stl`, `-hard.stl` | With a snap: the front wall and the ends only 14 mm high (18 on the hard one), so the U goes in more easily, with a notch at each screw so the M3 heads and the screwdriver get through, and a tongue that clicks over the top edge of the web as the U goes down. To take it out, push the tongue's grip (7 mm) forward and lift. Three clicks, to print all three and keep the one that suits your printer and filament (see below) | Upside down, already oriented, with supports from the bed under the low front wall and ends |

| Click | Tongue (`T_T`) | Tooth over the web (`HOOK_D`) |
|---|---|---|
| soft | 1.8 mm | 1.2 mm |
| medium | 2.4 mm | 1.6 mm |
| hard | 3.0 mm | 3.0 mm (front wall and ends 18 mm) |

1. Screw the hanger to the droid (2 x M3 countersunk; on the plain one, through the holes in its front wall; with the snap, through the notches).
2. Put the lidar on the base and the base in the U, as above.
3. Drop the U's web into the slot (with the snap: until it clicks).

It does not take away any tilt: the lidar touches the droid before it touches the hanger, with
either U.

## Changing it

`lidar_mount.scad` (OpenSCAD) has every size at the top: ear height, slot width and angle, the
play between ear and wing, how far the U stands off the droid, the M3 spacing. It is built on
`baselidar.stl`, the lidar base it started from.

```
openscad -o lidar-base.stl -D 'part="base"' lidar_mount.scad
openscad -o lidar-u.stl    -D 'part="u"'    lidar_mount.scad
openscad -o lidar-u-short.stl -D 'part="u"' -D 'STANDOFF=15' lidar_mount.scad
openscad -o lidar-u-short-near.stl -D 'part="u"' -D STANDOFF=5 -D SLOT_SHIFT=10 lidar_mount.scad
openscad -o lidar-hanger-near.stl -D 'part="hanger"' -D snap=false -D STANDOFF=5 -D SLOT_SHIFT=10 -D H_FRONT=1.5 lidar_mount.scad
openscad -o lidar-hanger-near-snap.stl -D 'part="hanger"' -D STANDOFF=5 -D SLOT_SHIFT=10 -D H_FRONT=1.5 -D T_T=1.5 -D T_W=20 lidar_mount.scad
openscad -o lidar-hanger.stl      -D 'part="hanger"' -D snap=false lidar_mount.scad
openscad -o lidar-hanger-snap-soft.stl   -D 'part="hanger"' -D T_T=1.8 -D HOOK_D=1.2 lidar_mount.scad
openscad -o lidar-hanger-snap-medium.stl -D 'part="hanger"' lidar_mount.scad
openscad -o lidar-hanger-snap-hard.stl   -D 'part="hanger"' -D T_T=3.0 -D HOOK_D=3.0 -D H_LIP=18 lidar_mount.scad
```

`part="mount"` gives both parts assembled (no lidar), `part="assembly"` with a rough C1 and
`tilt=<degrees>` to check the clearances (`with_hanger=true` adds the hanger, `u_lift=<mm>` lifts
the U out of it). The hanger's sizes (play, walls, tongue, tooth) are under "hanger" in the file;
`tests/test_hanger.py` (pytest, needs OpenSCAD) checks that the U fits it without touching, that the
snap holds it down and that the lidar tilts as far as without it.

Notes:

- `baselidar.stl` has 8 non-manifold edges that OpenSCAD's CGAL refuses, so the base is rebuilt
  from its own outline (same size and holes, its 1.55 mm thickness); its top only wobbled by 0.06 mm.
- The long U stands 25 mm off the base's back edge so that the lidar (41.3 mm tall, upside
  down) clears the U's web down to almost -30°; the short one, 15 mm, trades tilt down for 1 cm less.
- One bolt per side means the angle is held by the wing nuts alone. If the droid's knocks move
  it, a second bolt per side as a fixed pivot is the next step.

The first version (±30° slots) was printed and test-fitted under the skirt; this one, with the
longer slots, is still to be printed. Still to be tried with R2 on the move.
