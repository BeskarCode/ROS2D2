# Where to put the distance sensors

*En castellano: [GUIA_COLOCACION_SENSORES.md](GUIA_COLOCACION_SENSORES.md)*

A guide to deciding where to put ROS2D2's two kinds of distance sensor on R2, the **VL53L0X** (laser)
and the **HC-SR04** (ultrasound): how far they reach, what they see and what they miss, and how to
combine them with the lidar so R2 has no blind spots.

The numbers in this guide are the ones ROS2D2 really uses: the Pico's firmware, the navigation and
the console's **Setup → Sensors** tab, which draws each sensor's cone on R2.

## The two sensors at a glance

| | **VL53L0X** (ToF, laser) | **HC-SR04** (ultrasound) |
|---|---|---|
| How it measures | Time of flight of a 940 nm infrared pulse | Time of flight of a 40 kHz sound pulse |
| Shortest distance | 3 cm | 2 cm |
| Longest distance in ROS2D2 | **1.2 m** (further away, the firmware reports "nothing") | **3 m** (the same) |
| Cone | **25°** (narrow) | **30°** (wider, with fuzzy edges) |
| Readings a second, each | **~32** | **5** (with all 5 connected) |
| How many the Pico board takes | 4 (VL1-VL4) | 5 (US1-US5) |
| Sees well | Clothes, legs, fabric, thin objects, dark things up close | Glass, mirrors face-on, large objects, dark things |
| Sees badly | Glass, very dark or shiny surfaces, direct sunlight | Fabric and clothes (they soak up the sound), angled surfaces, thin objects |

In short: the **VL53L0X** is fast and accurate up close, and the **HC-SR04** reaches further and sees
what the laser does not (glass). They complement each other, and both complement the lidar.

![The VL53L0X and HC-SR04 cones seen from above, to scale](img/guide_cones_top.svg)

## VL53L0X: the laser

### Range

The chip can reach 2 m in ideal conditions, but indoors and with its normal settings it gives
reliable readings up to **1.2 m**, and ROS2D2 cuts it there. Below **3 cm** it does not measure well.

### The cone

It sees a **25°** cone. How wide it is at each distance:

| Distance | Cone width |
|---|---|
| 20 cm | 9 cm |
| 50 cm | 22 cm |
| 1 m | 44 cm |
| 1.2 m | 53 cm |

(The maths: width = 2 × distance × tan(12.5°) ≈ 0.44 × distance.)

Within the cone it gives **a single distance**, roughly that of whatever returns the most light. It
does not say where in the cone the object is.

### What fools it

- **Glass and acrylic**: the infrared goes through or bounces off; it may not see a glass door.
- **Matte black surfaces** (and some black fabrics): they return little light and the range drops a
  lot, sometimes by half.
- **Shiny surfaces at an angle** (a mirror, a polished floor): the light bounces away and does not
  come back.
- **The sun**: in full sunlight the range falls a lot. Indoors this is not a problem.
- **A cover in front**: a plastic cover, even a clear one, can reflect back and give false, very short
  readings. Better the sensor in the open, behind a hole, and not sunk into a long tube.

### What it is good at

- **Fast**: ~32 readings a second each. It is the best one for stopping in time.
- **It sees clothes and legs**, exactly what ultrasound sees badly.
- **Several do not disturb each other**, even looking at the same area.

## HC-SR04: the ultrasound

### Range

The datasheet says 2 cm to 4 m. In practice, from about 3 m the readings often fail, and ROS2D2 cuts
it at **3 m**.

### The cone

The datasheet says 15°, but in practice it detects in a cone of about **30°**, with fuzzy edges: a
large object at the edge is seen, a small one is not. How wide it is:

| Distance | Cone width (30°) |
|---|---|
| 50 cm | 27 cm |
| 1 m | 54 cm |
| 2 m | 1.07 m |
| 3 m | 1.61 m |

(The maths: width = 2 × distance × tan(15°) ≈ 0.54 × distance.)

### Slow, and taking turns

An HC-SR04 cannot ping again until its echo is back or the longest wait has passed (about 38 ms). If
two ping at once, one may hear the other's echo. So the Pico pings them **one at a time**, in turns,
40 ms each: with all 5 connected, **each one measures 5 times a second**.

And the navigation does not believe an obstacle until **3 readings** see it (so a ghost echo does not
make it stop). With the sonar that is **about 0.6 s**; with the VL53L0X, about 0.1 s. At 0.3 m/s, in
0.6 s R2 moves **18 cm** before reacting to what a sonar sees. For stopping close up, the VL53L0X is
better. The sonar is for seeing further and for what the laser misses.

### What fools it

- **Fabric, clothes, curtains, cushions**: they soak up the sound. A person in a coat may not be seen
  until they are very close.
- **Angled walls**: if a smooth surface is not facing it (more than about 30-40°), the sound bounces
  away like a ball and does not come back. A smooth wall seen at a slant can be invisible.
- **Thin objects**: chair legs, poles, cables. They return very little sound.
- **The floor**: see the next section; it is the most common mistake when they are mounted low.
- **A cover in front**: sound does not go through plastic. Both "eyes" must be in the open, with the
  hole a bit wider than the eye; if the hole is a long, narrow tube, the sound bounces inside and
  gives false, very short readings.

### What it is good at

- **It sees glass** and mirrors face-on, which the laser and the lidar do not.
- **It reaches further**: 3 m against 1.2 m.
- **Light and colour do not affect it.**

## The height: keep them from seeing the floor

This is the most common mistake. A sensor looking straight ahead, with its cone, ends up touching the
floor at some distance, and from there it reads the floor as if it were an obstacle:

> distance where it meets the floor = height ÷ tan(half cone)

| Sensor height | VL53L0X (half cone 12.5°) | HC-SR04 (half cone 15°) |
|---|---|---|
| 5 cm | 23 cm | 19 cm |
| 10 cm | 45 cm | 37 cm |
| 20 cm | 90 cm | 75 cm |
| 27 cm | **1.2 m** (no longer sees the floor within its range) | 1.0 m |
| 40 cm | — | 1.5 m |
| 80 cm | — | **3 m** (no longer sees the floor within its range) |

![Where each sensor's cone meets the floor, by its height](img/guide_floor_side.svg)

In practice:

- A **VL53L0X** looking straight ahead needs to be **about 27 cm or more** above the floor never to
  see it. Lower than that, it can be **tilted a few degrees up**: the mounts turn in 10° steps.
- An **HC-SR04** only sees the floor if the floor sends the sound back. A hard, smooth floor seen at a
  grazing angle usually bounces it away, but a rug, a rough floor or a tile joint can give an echo. If
  a low sonar reports a fixed obstacle at the same distance when there is nothing there, it is the
  floor: raise it, tilt it up, or lower its range in the console (`range_max`).
- The console draws each cone in 3D on R2. If a cone meets the floor within its range, you see it
  there.

## The sensor that looks at the floor (steps)

A VL53L0X **tilted down more than 30°** becomes a floor sensor: it no longer looks for obstacles, it
checks that the floor is still there. In the console, set its tilt (`pitch_deg`, positive = down). With less
tilt (10° at least) you can pick it yourself: *normally sees* → *the floor*.

- On a flat floor it always reads the same: height ÷ sin(tilt).
- If it reads **less**, there is something low ahead: R2 stops.
- If it reads **more**, or nothing, there is a step or a hole: R2 stops.
- How much less or more: a thing or a step of **3 cm** (*stops for*, on its card). At 40° that is a reading
  4.7 cm shorter or longer.

Once mounted, press **Calibrate floor** on its card, with R2 still on a flat floor and nothing in front: R2
then uses what it really reads instead of the sum above. Do it again if you move it.

![The floor sensor: a VL53L0X 10 cm up, tilted 45°](img/guide_floor_sensor.svg)

How far ahead of R2 it looks is height ÷ tan(tilt). Examples:

| Height | Tilt | Reads on a flat floor | Looks ahead |
|---|---|---|---|
| 10 cm | 45° | 14 cm | 10 cm |
| 15 cm | 40° | 23 cm | 18 cm |
| 20 cm | 35° | 35 cm | 29 cm |

It has to look **further ahead than R2 needs to stop**. The faster R2 goes, the less tilt and the
more height. And a black, shiny floor may not return the light, which reads as "no floor": try it on
the real floor.

## How many and where: covering without gaps

### What the navigation does with them

- The autonomous modes **only move where some sensor is looking**. With nothing behind, R2 does not
  back up: it stops and turns. With nothing ahead, it does not set off. So **you need at least one
  looking backwards** if you want R2 to be able to reverse.
- R2 stops when any sensor sees something inside its **safety circle** (`safety_radius`, in the
  navigation settings). Each sensor can also have its own **stop distance** (`stop_distance`) in the
  console, to stop **earlier**: the larger of the two counts.
- An obstacle counts once **3 readings in a row** see it (and stops counting after 3 empty ones). So
  a slow sensor like the HC-SR04 reacts later: keep it in mind with the speed.
- The floor sensor does not count for "where can I go": only for stopping.

### Spreading the angles

So that there are no gaps between two sensors, the angle between them must not be more than their
cone's width: **25°** between two VL53L0X and **30°** between two HC-SR04. Spread further apart, at
some distance there is a strip neither of them sees.

![Two VL53L0X 25° apart and 50° apart](img/guide_spacing.svg)

The lidar sits on the front leg and sees **200°** in a plane at its height (about 24 cm). Ahead it
sees far and in detail, so **there is no need to fill the front with sensors**: they would repeat
what the lidar already sees. The sensors go **where the lidar does not reach**:

1. **What is outside its plane**: a table edge above it, a step below it.
2. **What the lidar does not see**: it is infrared like the VL53L0X, so it does not see glass or
   matte black well either. An **HC-SR04 at the front** covers that.
3. **The sides**, where R2 brushes things when it turns on the spot, at two heights: low down (the
   feet, the base of furniture) and at the boosters (the widest part of the body).
4. **Behind**, where R2's body hides it from the lidar. R2 hardly ever backs up (only a short step to
   look for another way), but when it turns the back of the feet sweeps sideways, and with no sensor behind
   it cannot back up at all.

### A proposal for R2

With **all 4 VL53L0X and 5 HC-SR04** the board takes, and **symmetric**: whatever one side sees,
the other side sees too. Each sensor looks straight out from where it is mounted.

| Sensors | Where | Looking | What for |
|---|---|---|---|
| 1 HC-SR04 | Front, centre, on the skirt, 28 cm | Ahead, 10° up | Glass, mirrors, what the lidar does not see |
| 1 VL53L0X | Front, centre, on the skirt, 30 cm | Ahead, 30° up | Table edges |
| 1 VL53L0X | Front, centre, on the skirt, 26 cm | 40° down | Floor sensor: steps and holes |
| 2 HC-SR04 | Sides, 60 cm (the booster pieces) | ±90° | The wide part of the body when turning: tables, chairs, people |
| 2 VL53L0X | Sides, 20 cm, on the outer face of each foot (about 38 cm from the centre) | ±90°, 5° up | Low things when turning: skirting boards, legs, the base of a sofa |
| 2 HC-SR04 | Back, at ±165° from the front (12 cm apart), 25 cm | ±170°: a little towards the centre, 10° up | The back of the feet when turning and the short step back |

The angles are as in the console: 0° ahead, positive to the left (±170° is 10° either side of
straight behind).

Why this way:

- **Ahead**, the lidar is in charge. The three sensors in the centre only watch what it does not see:
  glass (HC-SR04), high things (VL53L0X tilted 30° up) and the floor (tilted VL53L0X).
- **At the sides**, each side is covered **at two heights**: the HC-SR04 at 60 cm reaches 3 m and sees
  the gap before turning; the low VL53L0X sees low things and stops quickly. At 60 cm, with its 30°
  cone, the HC-SR04 does not touch the floor until about 2.2 m: no false obstacles. The low VL53L0X, at 20 cm,
  would see the floor at 0.9 m looking straight: tilted 5° up it no longer touches it within its range
  (1.2 m).
- **Behind**, two are enough: R2 does not drive backwards, it only backs up a little to find another
  way out. Each one is turned 10° towards the centre so the cones **cross straight behind**, at about
  70 cm; closer than that there is a 12 cm strip. Together they cover from 155° to 185° on each side.
  If you point them straight out (±155° or ±165° without turning them), their inner edges move apart
  and straight behind there is a blind wedge that grows with distance.
- **The three centre sensors** sit one above the other, so the layout stays symmetric.

![The placement proposal on R2, seen from above](img/guide_proposal_r2.svg)

![The sensors' heights, seen from the side](img/guide_heights_side.svg)

The console starts from this proposal: it is the package's `ros2_ws/src/r2_sensors/config/sensors.yaml`
(names, positions, angles and Pico pins), until you save your own from **Setup → Sensors**.

This is not the only way: the console shows the coverage in 3D and from above, and warns in **Blind
within 50 cm** about blind sectors left close to R2.

## Checking it

1. Place the sensors and enter them in **Setup → Sensors**: position (x, y, z), where they look
   (`yaw_deg`, positive = left) and the tilt (`pitch_deg`, positive = down).
2. Look at the 3D view: each cone should reach its range **without touching the floor**, except the
   floor sensor's.
3. Look at the coverage figures (near, far) and the **Blind within 50 cm** line.
4. With R2 still and nothing ahead, every live reading should be steady. One that reports a fixed
   distance with nothing in front is seeing the floor or a part of R2 itself.
5. **Check** on each free sensor's card, **Calibrate floor** on the floor one's.
6. Pass in front of each sensor with your hand, a pane of glass and a coat, and see which one sees
   it.

---

The drawings are made by `python hardware/sensor_mounts/guide/make_beams.py`, from the same numbers
ROS2D2 uses. If any of them changes, regenerate them.
