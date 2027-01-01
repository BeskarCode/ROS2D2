<p align="center">
  <img src="media/ros2d2-logo.png" alt="ROS2D2" width="420">
</p>

# ROS2D2 web console · User manual

[Versión en castellano](MANUAL_es.md)

## Contents

- **Before you start**
  - [Network and safety](#network-and-safety)
  - [The header](#the-header)
- **[Live](#live)**: watching R2
  - [What R2 sees](#what-r2-sees)
  - [What it does and why](#what-it-does-and-why)
  - [Cameras](#cameras)
  - [Warnings](#warnings)
  - [R2 live in 3D, in Lichtblick](#r2-live-in-3d-in-lichtblick)
- **[Navigation](#navigation)**: how R2 drives on its own
  - [The floor map](#the-floor-map)
  - [Starting a mode: PS + L2](#starting-a-mode-ps-l2)
  - [Patrol and Free roam](#patrol-and-free-roam)
  - [Explore](#explore)
  - [Go forward](#go-forward)
  - [Safety circle](#safety-circle)
  - [Lost sensors and odometry](#lost-sensors-and-odometry)
  - [Only where it can see](#only-where-it-can-see)
  - [In the simulation](#in-the-simulation)
  - [Telemetry](#telemetry)
- **[Map and route](#map-and-route)**
  - [New map and saving it](#new-map-and-saving-it)
  - [Where R2 is on a saved map](#where-r2-is-on-a-saved-map)
  - [Goals on the map](#goals-on-the-map)
  - [The patrol route](#the-patrol-route)
- **[Remote control](#remote-control)**
  - [Controllers](#controllers)
  - [Shortcuts](#shortcuts)
- **[Phone](#phone)**
  - [Guest mode](#guest-mode)
- **[Setup](#setup)**
- **[Cameras and dome](#setup--cameras-and-dome)**
  - [The dome](#the-dome)
- **[Sensors](#setup--sensors)**
  - [In use or ignored](#in-use-or-ignored)
  - [What a sensor normally sees, and calibrating the floor](#what-a-sensor-normally-sees-and-calibrating-the-floor)
  - [The lidar's card](#the-lidar-s-card)
  - [IMU](#setup--sensors--imu)
- **[Motion](#setup--motion)**: speeds, turns and distances
  - [Drive calibration](#drive-calibration)
  - [Saved settings](#saved-settings)
- **[Modes and controllers](#setup--modes-and-controllers)**
  - [Remote and phone](#remote-and-phone)
  - [Follow a colour](#follow-a-colour)
  - [Come here](#come-here)
  - [Gestures](#gestures)
- **[System](#setup--system)**
  - [What the Pi finds](#what-the-pi-finds)
  - [The Pico board, live](#the-pico-board-live)
  - [How busy each part is](#how-busy-each-part-is)
- **[Runs](#setup--runs)**: what R2 did, second by second
  - [The run from above](#the-run-from-above)
  - [The decision](#the-decision)
  - [The graphs](#the-graphs)
  - [What happened](#what-happened)
  - [Time and distance by itself](#time-and-distance-by-itself)
  - [How many runs are kept](#how-many-runs-are-kept)
  - [Open a run in Lichtblick](#run-in-lichtblick)
- **[Goals](#setup--goals)**: the trophies, the records and the days
- **[Advanced](#setup--advanced)**
  - [The settings file](#the-settings-file)
  - [The simulator](#the-simulator)

The console is served by the Pi inside R2: open `http://<pi>:8080` in any browser on the same network
(the Pi's address on your home network, or `10.42.0.1` on R2's own WiFi). It has two views, in the
bar at the top: **Live**, to watch R2 while the modes act (it sends nothing but STOP), and **Setup**,
to set up and test every part. The console is in English; this manual lives on GitHub. Every button has a tooltip: hold the mouse over it, and each card or tab has a **How it
works** button (or a **?**) that opens its help in a window (Close, Esc or a click outside closes it).

<a id="network-and-safety"></a>

**Network and safety.** The pages talk to ROS through a bridge, foxglove_bridge by default
(`web_bridge:=rosbridge` in `R2D2_ARGS` for rosbridge), which only lets through the topics
and services the pages use: nothing else can be published, called or changed through it, and no
action goal can be sent. Any computer on the same network can **still** move the virtual pads (within
the 20 % stick limit, one owner at a time, and the Mega stops after 300 ms without them), change the
navigation settings live and press STOP. The bridge is not on the network: it only listens inside the
Pi, and the pages reach it through the console's own address (`:8080/rosbridge`), which only takes
the Pi's own pages, so a web page of another site cannot reach it. A program on the network that
pretends to be a page is still held to that list, and there is no password, so use R2's own WiFi
(`10.42.0.1`) or a network you trust. With rosbridge, it must be 2.7.0
or newer: an older one is not started (the console then does not connect); update it with
`sudo apt-get install --only-upgrade ros-${ROS_DISTRO}-rosbridge-suite`.

<a id="the-header"></a>

The header is the same on every desktop page. After the menu:
- **The mode pills**: the automatic mode on (one at most; Gestures adds *come here* while it brings
  R2 to someone) and **Face tracking** when it is on. Nothing on: no pill.
- **A row of small icons**, one per part: real droid or simulation, the computer R2 runs on (Pi 4,
  Pi 5 8 GB or Simulation), the WiFi (this browser's link to the Pi, with its quality beside it: 100 % is 72 Mbit/s;
  amber under 39, red under 13, as the signal weakens; hover it for every device on R2's WiFi; by
  cable it says so), ROS (the console's link to ROS), the Mega, the Pico board, the Lidar, the
  IMU, the cameras, the foot controller and the dome controller (a real PS3 Nav, or the virtual one
  of the Remote window or the phone); the droid's own icon is an R2. They are **green while all is
  well** and **grey while not known yet**, and change colour when something needs you: **amber** look at it (the simulation, the IMU not levelled, no scans lately),
  **red** it is not there; **dark grey** it is not used (no controller paired, no camera). Hover an
  icon for its name and state; a click opens where it is set (`setup.html#system`, `#sensors`,
  `#sensors/imu`, `#cameras`, `#modes`); each Setup tab has its own address.
- **What the Mega runs**, written beside its icon: the console finds it out by itself. With **Padawan360** the
  two Navs' icons become one, the Xbox 360 controller's.

  | Shadow (ShadowMD Lite or the classic ShadowMD) | Padawan360 |
  |---|---|
  | <img src="media/manual/header-shadow.png" alt="The header with a Mega running Shadow" width="400"> | <img src="media/manual/header-padawan360.png" alt="The header with a Mega running Padawan360" width="400"> |

- **The Pi's clock**: inside the droid the Pi has no internet and a Pi 4 has no clock with a battery,
  so it starts from the time it had when it went off. When its clock and this browser's differ by a
  minute or more, the console sets the Pi's (a short note says so; not while an automatic mode
  drives). It needs `setup/install_power.sh` run once on the Pi.
- **Pi** and **Pico** load bars, small and grey, coloured only in their high zones (the same as the
  rings of Setup → System): the Pi's CPU, RAM used and temperature; the Pico's two cores, its
  temperature and the memory it uses. Hover a bar for its number. The Pico's memory needs its
  firmware from 2026-12-19 or later: an older one shows "no data". The bars are asked for only while
  the page is in sight.

On a screen narrower than about 1500 px the menu shows its icons only (hover one for its name), so
the header and its STOP stay on one line.

If R2 stops answering, a window says so and goes away by itself when it is back. **Ctrl+S** saves the page you are on, from
anywhere on it.

The red **STOP** after them is on every desktop page and never asks: it lets the Remote
window's Navs go, cancels the go-to goal and switches the automatic mode and face tracking off. If
something does not answer it says what, in red, and tells you to use the controller. The header
stays at the top of the screen as you scroll, and every window (a confirmation, Details, the
Remote) opens below it, so the STOP stays on screen and usable while any window is open.

---

## Live

![Live: R2 going forward by himself in the simulator, the map he is making, and what he does and why](media/manual/console.png)

Live is for watching R2 while the modes act, as a companion to the controllers: it sends nothing but
the header's STOP (everything that commands R2 is in Setup or on the controllers). Two columns,
stacked on a narrow screen with *What R2 sees* first:

- <a id="what-r2-sees"></a>**What R2 sees**: the floor from above (2D) and R2 in 3D, side by side or one of them (*2D · 3D ·
  Both*, remembered in this browser; with *2D* the 3D view is not drawn). The lidar's points, each
  sensor's beam, the free circle, the safety circle, the heading it chose and, while R2 is localized,
  the map and the patrol route (see [Navigation](#navigation)). *Layers*, folded: sensor
  beams, trail, map and route, 2D follows R2 (the map stays centred on R2 as it moves; remembered in
  this browser), 3D follows R2, the 3D room and the 3D model. Drag the 2D map to move it and turn the
  wheel to zoom; **Centre on R2** puts R2 back in the middle at the usual size.
- The button with the arrows, in the corner of **What R2 sees**, leaves only the map on the whole screen (handy on a phone); STOP
  stays at the top. Press it again to go back.
- <a id="what-it-does-and-why"></a>**What it does and why**: the navigator's state in one sentence with its reason (*avoiding: chair
  ahead*) and, when something stops it, **who**: *Stopped by tof_floor: no floor (47 cm; the floor is 35
  to 45 cm)* (*memory*: something it saw a moment ago and no sensor sees now). Then the heading against where R2 faces and how much room is free, the speed asked for and the
  one really measured by the odometry, and the turn; in Patrol and Free roam what the head is doing,
  in Come here and Explore what it is doing. The mode on shows at the top with the time it has been on and the distance
  R2 has gone; when it ends, the last one stays. Under it, what R2 moves with: the drive **calibration** in use (or *none yet*) and the
  saved settings that are the ones of now; each is a link to Setup → Motion, where it is changed. *Advanced*, folded: every sensor's
  reading (the Telemetry of [Navigation](#navigation)), the age of the odometry, the tries and the
  lidar's points.
- <a id="cameras"></a>**Cameras**: each camera's picture, numbered left to right: the plain picture, or the one with the
  face boxes while something uses the faces (tracking, a mode, Pixelate or Show faces, set in Setup →
  [Cameras and dome](#setup--cameras-and-dome)). A picture says OFFLINE after 3 s with no news from its
  camera. In the Gestures mode, the gesture it sees and how long it has been held, on that camera's
  picture. *Hide* folds them all: no picture and no face is sent while hidden, which saves the Pi and
  the WiFi (remembered in this browser). Below, the dome's estimated angle on a dial, whether it is
  turning, and *face tracking on*; to its right, how many faces are in view and one icon per gesture
  with how many times it was seen since the page opened (the last one ringed in yellow; a new one pops); *Last faces*, folded: the last faces seen, when, by which camera and
  where.
- <a id="warnings"></a>**Warnings**: what happened while the page was open, newest first, with the time: the navigator
  stopping, waiting or giving up (with why), a sensor lost, a part of the header going amber or red,
  and the Mega's warnings (runaway, impact, gave up, did not confirm, ERR). Repeats within 2 s count
  once; the last 50 are kept. Warnings and the *Mega log* share the bottom panel, one tab each (the page remembers which; the
  count of warnings turns red when one is serious): the *Mega log* is what goes to the Mega (→) and what it answers (←),
  like `tail -f`, with *Pause*, *Clear* and *show replies*. The whole log is also in Setup →
  [System](#setup--system).

The dome's controls, face tracking, Pixelate and Show faces are in Setup → [Cameras and
dome](#setup--cameras-and-dome); the mode PS + L2 starts, in Setup → [Modes and
controllers](#setup--modes-and-controllers); a goal by a click, the map and the route, in Setup →
[Motion](#setup--motion); the simulator, in Setup → [Advanced](#setup--advanced). The old Navigation
page (`nav.html`) leads here, and `nav.html#settings` to Setup → Motion.

<a id="r2-live-in-3d-in-lichtblick"></a>

**R2 live in 3D, in Lichtblick.** The **Open in Lichtblick** button (at the top of *What R2 sees*) opens this
computer's [Lichtblick](https://github.com/lichtblick-suite/lichtblick) app (free, no account) already
connected to R2: its 3D model, the lidar points around it and the graphs of what was asked and what was
measured, while it drives. The first time:
1. Install Lichtblick on the computer.
2. On Windows, run `lichtblick-links.cmd` once: Lichtblick does not register its links well and the button
   would not open it. Download it from the **?** beside the button.
3. Press the button and let the browser open Lichtblick.
4. Choose the "R2 runs" layout ([how to import it](tools/lichtblick/README.md)).

If it does not open, a help window gives these steps and the address to connect by hand:
`ws://<R2's address>:8080/lichtblick`. It only looks: nobody can drive R2 or change anything through that
connection. The Pi only works for it while somebody is connected (three computers at most) and stops 10 s
after the last one leaves. If the Pi does not have foxglove_bridge, the button is not shown.

---

## Navigation

Nav2 (the optional navigation stack) runs only on the Pi 5 and in the simulation. There it plans and follows the goals on the map and the patrol route instead of the built-in A\*, and its speeds still go through R2's own safety: Nav2 cannot drive R2 past anything its sensors see. Everything else works the same on every Pi, and a header icon shows which computer R2 runs on.

![Live: what R2 sees in 2D, in 3D and both at once](media/console-navigation-modes.gif)

Video of every mode in the simulator: <https://youtu.be/Smfn6zQICm0>

<a id="the-floor-map"></a>

**The map** (Live → *What R2 sees*, 2D): the floor around R2 seen from above. The lidar's points are cyan, each
sensor's beam is drawn in its colour, and the green dashed circle is the free space round R2 (with
the distance, *36 cm free*): it reaches the nearest thing the lidar **or any distance sensor** sees,
measured from R2's centre (each sensor's own reading is measured from the sensor, so the numbers
differ). In Setup → [Motion](#setup--motion) → *Map and route* (and in the simulator),
**click the floor** to send R2 there (the goal is a green flag); *Cancel goal* forgets it. Live only
shows it; there, *sensor beams* and *trail* (under *Layers*) show or hide the beams and the way R2 has gone.
R2 only drives there when the automatic mode is on (Go to a point, see [Modes](#setup--modes-and-controllers)). Go to
a point is for the simulator: to try the sensors' layout before building it (on the droid, without wheel
encoders, its position drifts).

<a id="starting-a-mode-ps-l2"></a>

**PS + L2 starts** (Setup → Modes and controllers, at the top): pick which mode PS + L2 on the foot
controller starts: one icon per mode (Go to a point, Go forward, Patrol, Follow a colour, Free roam, Come here, Gestures, Explore; hover one for its name); the green text says which one
is on. Only the controller switches a mode on: that keeps someone with the controller in hand
whenever R2 starts moving by itself. **Stop** switches it off from the page; if the Mega does not answer, the log says so. Picking a mode here is
the same as giving it PS + L2 in [Modes](#setup--modes-and-controllers): the mode that had PS + L2 gets the picked
mode's old combination, so none is lost.

<a id="patrol-and-free-roam"></a>

**Patrol and Free roam**: R2 strolls slowly on its own (15 cm/s by default), changing course now and
then, sometimes stopping to look round with the dome, and saying hello (a sound) to a new face that
comes close; the dome follows the faces all the time, walking too. Something in the way: it stops, and
if it stays blocked it turns away (120-180°). **Patrol** keeps near where it was switched on: the amber
dashed circle on the map is its radius (200 cm by default; approximate, the odometry drifts), and outside
it the new courses point home. **Free roam** is the same without the circle, and with the lidar it picks its new courses (and the way it turns away) among the most open ones, preferring places it has not been in the last two minutes. Under the state, what the
head is doing (*walking*, *looking around*, *saying hello*, *turning away*) and, in Patrol, how far it
is from the start.

<a id="explore"></a>

**Explore**: R2 moves about on his own towards what he has not seen yet (Free roam goes where there is room). He looks for the edges of what is on the map (floor he knows
beside floor he has not seen), goes to the one that is worth most for how far it is, waits for the map to
grow and looks again. When there are none left he saves the map as `explore` and
goes on round the places he has not been to for longest, until he is switched off or the time is up; with
*all seen: back to the start* on (off as it comes) he goes back to where he was switched on and stops. It needs the map on: *New map* in [Map and route](#map-and-route); without it, Live says
*needs the map on* and he does not move. He goes slowly (20 cm/s), looks for nothing further than 8 m from the start and for
15 minutes at most; the three can be changed in Setup → [Motion](#setup--motion) → *Explore*. An edge he
cannot get to is left and he tries another (again after 3 minutes: it may have been someone in the way). Live says what
he is doing, for how long and why. He gives goals only: the safety circle, the braking and the sensors work as
in *Go to a point*, and touching the stick takes the control back at once. Switched off half-way, the map is still
there: save it in *Map and route*. Only tried in the simulator so far.

<a id="go-forward"></a>

**Go forward**: R2 drives straight on along the way it was facing, steering round things. When it is
boxed in (or the only way out is well off to a side) it turns slowly on the spot looking for a free
way and carries on along it; after a full turn with no way out it stops and plays the *give up* sound.
Before that search it first waits a moment (*wait before backing up*, 1.5 s: a person walking past moves
on) and then backs up a little (*reverse max*, 30 cm, at *backing-up speed*, 15 cm/s), only if *allow reverse* is on and something looking
behind sees it free. If it was not getting anywhere (pushing something it cannot see) it backs up at
once. With something so close that it cannot even turn on the spot (closer than *room to turn*, 40 cm from its centre) it says *stuck* and stays still. It checks this all the time it turns, in *Go to a point* too: if someone comes that close, it stops turning at once. *Room to turn*
cannot be less than *half the body width*: the feet sweep at least that much when it turns.
Patrol and Free roam do the same; after giving up three times in a row without getting out they stop
until the mode is switched again (that ends the endless turning in a closed room).
Something that suddenly steps in front of it (a person walking past) makes it stay still for *wait for
something that appears* (1 s); if it is still there, it backs up without the first wait. Between two
equal ways round something, *keep to its side* (Go forward and Go to a point) makes it keep the one it
already took instead of swapping from side to side; 0 turns that off.

<a id="safety-circle"></a>

**Safety circle**: the red dashed circle round R2 (*safety circle* in Settings). R2 does not drive on
while something is inside it ahead (within *circle watched ahead*, 90° each side by default: the
whole front half, which driving forward brings closer): it turns away until it is clear. Something
behind does not stop it.
To pass between things it needs a corridor *half the body width* (36 cm) to each side of its centre;
the circle must stay wider than that. The speeds it works out are turned into foot units with the
Mega bridge's calibration (*foot_calibrate*), so after a calibration the limits match the feet.
The faster R2 goes, the bigger the circle ahead grows, by the distance it needs to stop (*real
braking*). When it has to stop for something in the way it cuts its speed at once, without a ramp.
The front ultrasonic sensors also add the way R2 covers before their reading is believed (they fire
one after another, so a new obstacle takes about 0.6 s to show with the five of `sensors.yaml`): at
30 cm/s they stop about 18 cm earlier. That time is `reaction_s` in `nav.yaml` (File tab); `null`
works it out from how many ultrasonic sensors are in use; it has no field in Settings.
Things only a sonar or ToF sees (a low box the lidar passes over) are remembered for *remember what
only the sensors saw* (Sensors, 6 s) once they are beside R2 and no sensor looks at them, so it does not
turn into them; what the lidar sees as well (a wall, a person walking past) leaves no trail. 0 turns it
off; switching mode forgets it all.

**Pi 4 and Pi 5**: on a Pi 4 the navigation decides 10 times a second and remembers what only the
sensors saw in 10 cm squares; on a Pi 5 (8 GB) it decides 20 times a second, in 5 cm squares. Every
mode works the same on both.

<a id="lost-sensors-and-odometry"></a>

**Lost sensors and odometry**: a sensor that was reporting and goes silent (the Pico unplugged, the
lidar stopped) is not taken as "nothing there": R2 stops (state *sensor lost*) and its reading shows
**LOST** in red with the seconds since it last spoke (hover a reading for its age). Without odometry
(*/odom*) R2 does not move either (state *no odom*); the line under the state says how old */odom* is,
in red when it is missing. On the droid the odometry comes from what went to the Mega plus the IMU
(the *dead_reckoning* node); in the simulator, from the simulated room.

**Settings**: every setting of how R2 moves on its own is in Setup → [Motion](#setup--motion), one card per group, each with a short written explanation under its slider (nav.yaml; a card shows **● n unsaved changes** while a change is applied but not saved, and the browser asks before the page is closed with it pending), in groups: safety circle, speed
(with *slowing down* for gentle slow-downs and *real braking*, the deceleration R2 really stops with:
measure it on the droid), what to do when blocked (Go to a point: how long it waits, how far it
backs up, when a try counts and how long the way must be clear), Go forward's slow search, **Patrol and
Free roam** (top speed, Patrol's radius, how often it changes course and by how much, how often and how
long it stops to look round, how big a face must be for a hello, how long a hello lasts and the wait
before another, when it turns away, how straight it heads home), **Explore** (top speed, how far, for how long, what it does when all is seen), and the distance sensors. The hello
and the sounds while looking round are in `nav.yaml` (`wander: hello`, `idle_sounds`). The safety circle cannot be smaller than 40 cm (half the body is 36 cm).
The safety circle must stay wider than *half the body width* and *room to turn* at least as wide: a change that
breaks that is refused, and the console's info line says why (for example `turn_room: must be at least half_width`).
With R2's measurements in `nav.yaml`'s `body` block (off as it comes), R2 uses its real shape: driving straight
it only needs its own width plus a margin, so it fits through doors the circle would not; it turns while
driving only as far as its body swings clear, and on the spot it still needs all of *room to turn*. The
measurements are from the point it turns about, and so must be the sensors' in Setup → Sensors.
A change applies at once (try it in the simulator); **Save** keeps it in `~/.config/ros2d2/nav.yaml`,
**Defaults** brings back the package's values for that card's group (it asks first; it sends the body width first or last, so none of
those checks refuses a step on the way). Until you save, R2 uses the defaults; a setting you
changed from its default shows in amber.

<a id="only-where-it-can-see"></a>

**Only where it can see**: in every automatic mode R2 only drives towards directions that a sensor
in use and reporting covers, as placed in Setup -> Sensors (each one's direction and field of view;
the lidar's blind sectors and floor sensors do not count). Forward needs something looking ahead; to
head somewhere no sensor sees it turns first and drives once a sensor looks there. Backing up needs a
rear sensor or a lidar that sees behind, with the way free: without it R2 does not back up, it stops
and turns instead (the status says *no sensor looks behind*). With nothing looking ahead it stays
stopped.

<a id="in-the-simulation"></a>

**Only in simulation** (Setup → [Advanced](#setup--advanced) → Simulator):
- **Room**: load a living room (sofa, table and chair legs, a low box), a narrow corridor with a
  door, several rooms joined by doors, or an event with people (one wearing the colour) and
  barriers. R2 goes back to its start; you can still add chair legs, boxes and people on top.
  **Reset room** (it asks first) puts the room back as it started and clears the trail.
- **PS + L2**: the simulated controller's PS + L2, to start and stop the
  mode it is set to.
- **on / off** next to each reading: simulate that sensor unplugged, to see what R2 does without it
  (sensors.yaml is not touched).

**R2 in 3D** (Live, *3D* or *Both*): the same in 3D, with the lidar's point cloud and the sensors' cones. Drag to orbit,
wheel to zoom. *3D follows R2* keeps it in the middle; *3D room* draws the simulated room (both under *Layers*).

<a id="telemetry"></a>

**Telemetry** (Live → *What it does and why* → *Advanced*): every sensor's reading. The bar fills as things get closer; the red mark is where R2
stops for that sensor, the thin mark the raw reading before filtering. An ignored sensor (see
[Sensors](#setup--sensors)) stays in the list, greyed and marked *ignored*, and is not drawn on the map. Below: what the navigator is doing and why,
and whether the Mega is connected (without it nothing reaches the feet).

The telemetry is only valid while it is current. Each reading is timed by when the Pi measured it,
not by when it reached the browser: if the connection falls behind and readings arrive more than
half a second late, a red notice says how late (*Data 2.3 s late: not reliable*), every row shows
*not current*, and the free circle and the lidar points are hidden. Do not drive by the screen
then. R2's own navigation runs on the Pi and is not affected.

### Map and route

![Setup → Motion → Map and route: a new map while R2 drives round the room](media/manual/setup-motion-map.png)

Setup → [Motion](#setup--motion) → **Map and route** uses the saved map or the one being made. The header of the panel says what
it is doing: *off*, *mapping*, or *localize in* and the map's name.

- <a id="new-map-and-saving-it"></a>**New map**: start a new map. Drive R2 round the room (with the controller or a mode) and the map
  grows under the floor view: free floor light, walls dark, what it has not seen yet left empty.
  It is drawn again every 5 s.
- **Save map as…**: keep the map under a name (the box puts it in lower case, with no accents and `-` for a space, as you type). The
  patrol route and where the map started are saved with it. Only while mapping.
- **Localize in ▾**: pick a saved map; R2 looks for where he is on it, and you say whether he is right (below).
  A name that is not a saved map is refused (*no saved map …*).
- **Map off**: no map; R2 navigates in odometry only, as before.

Once the map is saved it asks *Use this map now* or *Keep mapping*. With the first, mapping ends and R2 looks for where
he is on the map just saved; you confirm it, as below, and he navigates on it.

*New map*, *Localize in* and *Map off* change the map with ROS2D2 running: nothing restarts and the page stays connected.
It takes a few seconds; meanwhile the header says *switching to …* and these buttons wait. If a map is being built it asks
first: what is not saved is lost. The choice stays after ROS2D2 restarts. A warning from the Pi (for example, no lidar odometry for mapping) shows as a notice.
The map does not change while an automatic mode drives.

<a id="where-r2-is-on-a-saved-map"></a>

**Where R2 is on a saved map**: once a saved map is chosen, R2 looks by himself, standing still, for the
place on the map that matches what the lidar sees. He never moves to do it, and nothing is taken for
granted until you say yes. The line above the buttons says how it goes:

- *87 %: R2 is where the map shows him now*: the map is drawn with R2 where he thinks he is, and the
  lidar's points should fall on its walls. The percentage is how often a search like that one was right
  in simulated houses, not how well the points match. **Yes, he is here** puts him there; **No** does not.
- *Cannot find where R2 is*: under 60 % no place is offered, and it says why (another place looks the
  same, a corridor, or what he sees is not on this map). Mark where he is yourself, or turn him round.
- **Place R2**: press on the map where he is, drag towards where he looks, and let go. He is fitted to
  the walls within 80 cm and 30° of your mark; if they do not match, your mark stays and it says so.
  Then *Yes, he is here*, as always.
- **Turn by hand**: turn R2 right round on the spot with the controller, slowly, with the way clear and
  nobody near (people hide the walls). The lidar sees much more like this. *Find R2* ends the turn early.
- **Find R2**: look again, whenever you like.

Until you say yes R2 is not localized: a click on the floor sends no goal, and says so. In a place that
looks the same from two sides the lidar cannot tell which one it is: place him by hand. Maps saved before
31 December 2026 work too, a little worse: save them again to keep the clean picture this search uses.

<a id="goals-on-the-map"></a>

**Goals on the map**: while R2 is localized (*loc ok*), a click on the floor in *Goal* mode sends the
goal on the map, and the planner finds the way round the walls. While mapping and not localized, the goal
goes in odometry; on a saved map it is not sent until R2 is placed and localized. A goal in odometry replaces a goal on the map: R2 does not go back to the
old one when it finds itself again. While mapping, R2 often reads *not localized yet: the map is still
growing*: drive it round a little more, or save the map and localize in it.

<a id="the-patrol-route"></a>

**The patrol route**: with *Route point*, each click adds a point to the route (up to 50; only where the map
knows the place; to send R2 to one point, press *Goal* first; on a phone one touch is a click, and two fingers zoom the map), drawn as
numbered amber points joined in a loop; the one R2 heads for is filled. *Clear route* forgets it.
With a route, Patrol goes round its points instead of strolling. Route points need R2 localized.
While localized in a saved map, the route (or *Clear route*) is saved with that map at once (*route
saved with …*); while mapping, *Save as…* saves it.

Under the buttons, one line says what the planner is doing, in cm (*following · point 2 of 4 · 120
cm to go*, *no path: goal inside a wall*), and the next one which planner is in use: *Planner: built-in
A\** on every Pi, *Planner: Nav2* only on a Pi 5. On a Pi 4 it reads *Planner: built-in A\* · Nav2:
needs Raspberry Pi 5*. If the hardware cannot patrol a route, the reason shows in amber.
With Nav2 the first line reads *following: following Nav2's plan* or *following: following the route
with Nav2*; a route point Nav2 could not reach is skipped and named (*skipped points 2, 4*). *Cancel
goal* stops Nav2's goal too; in Patrol with a route R2 then waits (*cancelled: waiting for a new goal*)
until a new route or another mode. In Patrol without a route there is no Nav2 goal: R2 strolls on with
its own sensors, as with the built-in planner.
If R2's own sensors stop it in front of something Nav2 does not see, R2 waits, backs up a little and
lets Nav2 try again; after *give up after* tries it stops (*gave up: the navigator could not get past*)
until a new goal, route or mode. Lost on the map, it stops at once (*localization lost*). If it has not
found itself after 15 s (*fallback_s* in nav.yaml), Patrol strolls on using only its own sensors until it
does, as with the built-in planner, and Go to a point gives up (*gave up: lost on the map*).

---

## Remote control

![The Remote window: the two virtual Navs](media/manual/remote.png)

The **Remote** button, on every page, opens two virtual PS3 Navs, the **foot** one and the **dome**
one, to try things at home without the real controllers. The Mega takes them exactly as real Navs:
the same buttons do the same things. It needs a Mega firmware with the virtual Nav
(`ENABLE_VIRTUAL_PAD` in ShadowMD Lite or the classic ShadowMD); each Nav's chip says how it is:

| Chip | Means |
|---|---|
| **virtual** | the window drives this Nav |
| **real Nav connected** | a real controller is on: the window warns before the first action, and if someone moves the real one, **the real one wins** |
| **no Mega** / **this firmware has no virtual Nav** | nothing to send to: the Nav is greyed |

While the window is open both Navs are "on" (their state goes out 20 times a second, like a real
Nav). **Closing the window, hiding the tab or leaving the page switches them off**: everything is let
go and the Mega stops the motors and the modes by itself, as when a real controller is lost. If face tracking
or an automatic mode runs on a virtual Nav, closing the window with its X or the Remote button asks
first (a hidden tab cannot ask). Only one Remote window is open at a time, across tabs.

### Controllers

- **Click** a button: press and release.
- **Hold a button 0.6 s**: it stays pressed (**HOLD**, yellow; it turns yellow as soon as the time is
  reached, so you know you can let go). Then press another button to send the **combination**: the
  held ones and that one together. Hold more than one to make longer combinations (*L2* + *Cross* +
  an arrow…).
- **Click a held button**, or press **Esc**, to let it go.
- **The stick**: drag the knob; it goes back to the centre when you let go. A click on the knob
  without moving it is **L3**.

### Shortcuts

![The Remote window: Shortcuts](media/manual/remote-shortcuts.png)

Every combination that does something, sent for you with **one click**, with a box to find one
(*holo*, *song*, *panel*, *Patrol*…). They come in three groups:

- **Automatic modes**: the combination each mode has in Setup → Modes (on / off).
- **Face tracking**: Dome PS + L2 (on / off).
- **MarcDuino actions**: ShadowMD Lite's default map (the one in its `CheatSheet.md`). A combination
  given to a mode is listed as that mode, as it no longer plays its action; free combinations are
  not listed.

The window presses the buttons in the order the Mega reads them: first the modifiers (Cross, Circle,
PS, L1, L2, L3), then the arrow, and with the dome Nav connected the modifier goes on the other Nav,
as the cheat sheet says (*Foot ↑ + Dome Cross*: every button says which controller it is on). After each
shortcut the list waits 1.2 s: the Mega ignores an arrow that comes less than a second after the
last one.

<a id="padawan360"></a>

### With Padawan360: an Xbox 360 controller

![The Remote window with a Mega running Padawan360](media/manual/remote-xbox.png)

If the Mega runs [our fork of padawan360](https://github.com/BeskarCode/padawan360JoyCon) with `ENABLE_ROS2D2 1`, the window is a virtual **Xbox 360
controller**, and so is the phone's: the left stick drives the feet and the right one turns the dome.
**Press Start first**: as on the real one, without it the feet do not move. The modes start with **L2 or R2
and the d-pad** (choose them in Setup → Modes), face tracking with L2 + R2 + ←, and **Shortcuts** lists
padawan360's own actions instead of MarcDuino's. A real controller in use always wins.

The Remote window and the phone share the same virtual controllers: only one drives at a time (the other
says *Another device is driving R2*), and their sticks go only as far as the limit in Setup → Modes.

---

## Phone

| Live | Controller | Controller, with its buttons |
|---|---|---|
| <img src="media/manual/phone-live.png" alt="Phone view, Live" width="300"> | <img src="media/manual/phone-drive.png" alt="Phone view, the two sticks" width="300"> | <img src="media/manual/phone-buttons.png" alt="Phone view, the sticks with the buttons of each Nav" width="300"> |

<img src="media/manual/phone-turn.png" alt="A phone held upright: turn it" width="170">

On a phone the console is only the basics: **what R2 sees and does, and the controller**. Everything else is
for a PC or a tablet; a phone that opens Live or Setup is taken to this view. Join R2's WiFi (`R2D2`) and open
**`http://10.42.0.1:8080/phone.html`**. On the iPhone, Safari's **Share → Add to Home Screen** makes it an
app, full screen and with its icon; it works the same on Android.

The phone is used **on its side**. Held upright it asks you to turn it, with STOP still at the top; if you
turn it while driving, the sticks are let go and R2 stops. Nothing happens when you turn it? Switch off the
phone's rotation lock.

- **Live**: R2 from above with what he sees (two fingers zoom, the button in the corner puts him back in the
  middle), what he is doing, the run's time and distance, and a button for each automatic mode with a
  combination in Setup → Modes, and for face tracking. A tap presses the combination, as on the controller;
  again, it switches it off. If the IMU is not level it says so, with **Level now**: R2 still, on a flat floor.
  If R2 is not calibrated, that is done in Setup, on a PC.
- **Controller**: the foot stick on the left and the dome's on the right, under your thumbs. **Buttons** shows
  each Nav's own ones (L1, L2, L3, PS, ✕, ○ and the four arrows), held while your finger is on them: hold one
  and press another for a combination. **The sticks only go so far**: 20 % of the controller's travel by
  default (Setup → Modes → Remote and phone), and the Pi keeps them there whatever the page sends, so from
  the phone R2 never goes as fast as with the PS3 Nav. A stick back in the centre stops that motor.
- **STOP** (always on screen): lets everything go, cancels the go-to goal and switches the mode and face tracking off. If something does not answer (no connection to the Pi, or no Mega) it says what did not stop, in red, and tells you to use the controller: it never says "Stopped" unless it was confirmed.

While the page is on screen the phone is the two Navs, on. **A locked screen, another app or a closed
page sends nothing**, and the Mega stops by itself, as when a real controller is lost. Only one device
drives at a time: if the Remote window or another phone is driving, this one says so and takes over a
second after the other goes quiet. A real Nav in use always wins.

<a id="guest-mode"></a>

**Guest mode** (Setup → Modes): the phone shows only the MarcDuino actions, in groups and with a search box,
and STOP, to lend it to someone. A tap sends one; **hold one** to make it a favourite with a short name, saved
on R2 for any phone. It is a convenience, not a lock: the speed limit is what keeps R2 slow.

---

## Setup

Setup has eight tabs, most used first: **Sensors** (with the IMU), **Cameras and dome**, **Motion**,
**Modes and controllers**, **System**, **Runs**, **Goals** and **Advanced** (the settings file and the simulator). Each has
its own address (`setup.html#sensors`, `#sensors/imu`, `#cameras`, `#cameras/dome`, `#motion`,
`#modes`, `#system`, `#runs`, `#goals`, `#advanced/file`, `#advanced/sim`); the old ones (`#imu`, `#file`) still work. A
tab with two parts has a switch at its top (*Sensors · IMU*, *Cameras · Dome*, *File · Simulator*).
Motion uses the common card layout: a list on the left; one card per group with the basics shown, the
rest under **Advanced (n)** and a **?** for its help; and the same action bar at the foot:
**Defaults**, **● n unsaved changes**, **Save**. On a computer screen the page does not scroll: each tab fills the window and its columns
scroll inside. **Save** keeps the tab's settings on the Pi (they apply at once);
**Save and restart** is only needed for the camera list, so it is only on the Cameras tab. It asks
first, and the Pi does not restart while an automatic mode drives: the page then says "Saved, but not
restarted" and why.

An **Unsaved changes** chip appears next to Save while a tab has changes not saved yet, and the
browser asks before you close or reload the page with them pending (it never asks when nothing is
pending, and it never gets in the way of a stop). The tabs work from the keyboard: Left and Right
(also Home and End) move between them. Controls that act at once, with no Save (the Remote card
here, the *in use* switch of a sensor, the lidar's USB), say **saves at once** beside them. Every
field has a visible label, and on a touch screen the tabs, sensor buttons and fields are big
enough to tap. A sensor card is reached with Tab; Enter or Space picks it.

### Setup → Cameras and dome

![Setup, Cameras](media/manual/setup-cameras.png)

The map on the left is R2 seen from above with each camera's fan; on the right, every camera
plugged into the Pi (or on R2's WiFi), with:

- **use** (on or off), **number** (the arrows move it left or right in the list), **size** and
  **turn** (the two arrows turn the picture a quarter each way: 0, 90, 180, 270°, seen at once),
- **points to** and **field of view**: where it looks on R2, so the dome tracking knows where a face is.

*Size* offers at most the fps this Pi runs the cameras at: 15 on a Pi 4, 30 on a Pi 5. An fps written
by hand in the File tab still wins; if it is above that, ROS2D2 says so in its log at every start.

Under the picture of the camera Come here uses, a line rehearses its stare (*staring 1.2 / 2.5 s*,
*CALLED*), moving nothing; while the Gestures mode is on, the same line says which gesture it sees.

*Identify* puts each number on its picture: cover a camera with your hand to see which picture goes
dark. Direction and field of view apply at once; turning a camera on or off or renumbering needs
**Save and restart**.


<a id="the-dome"></a>

**Dome** (the *Cameras · Dome* switch at the top; `setup.html#cameras/dome`): what was the Console's
dome card. The cameras' pictures, numbered left to right, with how many faces it sees, the best score
and where the best one is. *Identify* shows each camera's number on its picture. *Pixelate faces*
blurs the faces it finds (for photos and videos of events); *Show faces* shows the face boxes even with
nothing using the faces. Both are remembered in this browser, and Live uses them too. The pictures and
the 3D dome are followed only while the Dome is open.

**Dome**: R2 in 3D with the dome turned as the Pi believes it is.

- The bar under it is the dome's speed (left / right).
- *Track* turns face tracking on or off: the dome turns to look at the nearest face. With several
  people it keeps looking at the first one, even if someone closer comes in; when it loses that face
  it waits 2 s with the dome still (the same face coming back is the same one), then picks the
  biggest face in view and says hello with a sound (`sound_new_face` in `dome_tracker.yaml`).
- *Dome to front* turns it back to the front.
- The dome has no position sensor: its angle is estimated from the speed commands. Time a full
  turn at speed 80 and type `360 ÷ seconds` in **°/s at speed 80**.
- *Simulate (no Mega)* tries the tracking with no Mega: the faces move as if the camera had turned.
  While it is on, an amber **simulated dome** icon shows at the end of the header's icons.
- *Camera view* draws where the camera looks.

### Setup → Sensors

![Setup, Sensors: each sensor picked shows its beam and its settings](media/console-sensors-setup.gif)

Three panels, as in a code editor: the **list** of sensors on the left (one line each), the map and R2 in 3D in the middle, and the **selected sensor** on the right with all its settings. The « and » buttons fold a side panel to a thin strip (click the strip to open it again) and the middle takes the room; the page remembers it.

R2 seen from above, to scale (rings every 50 cm), and R2 in 3D (*Top*, *3D* or *Both*).

- **Drag a sensor** on the map to move it. Click its card to set where it **points**, how wide it
  sees (**field of view**), how far (**range**), its **height**, how much it **tilts down**, and at
  what distance R2 **stops** for it. R2 stops for a sensor at the larger of its own distance and the
  safety circle (the card says where the circle falls for that sensor); a smaller distance does not
  bring R2 any closer, and the lidar always uses the circle.
- **colour**: each sensor can take one of 9 fixed colours, used on the map, in 3D, on its card and next
  to its connector on the board (System); the ones another sensor uses look faded. The button next to it brings back its type's colour.
- **Red dots** are places near R2 that no sensor covers; the numbers under the map say how much of
  the floor is covered up to 50 cm and 100 cm, and where R2 is blind. The dashed red ring is the
  **navigation's safety circle**, to set the sensors against it.
- Over the list: **Connected only** hides the sensors that are not measuring; **Hide all** and **Show
  all** hide or show every beam (and the lidar's points) on the map at once, like each card's eyes.
- **Test object**: pick one (chair leg, person, wall, low box) and drag it: the sensors that would
  see it light up, with the distance they would read.
- **Add sensor** takes the first free connector of the Pico board; **Remove** takes it out.
- Each card says whether the sensor answers (*plugged in*, *not responding*...). The lightbulb makes
  its connector's LED blink on the board, to find it.

<a id="in-use-or-ignored"></a>

**In use / ignored**: the switch on each card. A sensor that gives false readings can be ignored in
one click: navigation and follow stop using it within a second or two, but it keeps measuring and its
reading stays on the card, greyed, so you can see when it is fine again and switch it back on. The
switch is saved at once (only that line); it stays ignored after a restart. If nothing in use is left
looking ahead, the console warns you: R2 will not move.

<a id="what-a-sensor-normally-sees-and-calibrating-the-floor"></a>

**Normally sees** (each ToF and ultrasonic): what the sensor reads when all is well.

![A floor sensor's card: normally sees the floor, its margins, Calibrate floor and the readings that stop R2](media/manual/setup-sensors-floor.png)

- **Nothing: free**: it looks into the open, and whatever it sees nearer than its stop distance stops R2.
  **Check** listens to it for a few seconds, with R2 still and nothing in front: it should see nothing. If
  it always reads the same, it is seeing the floor or a part of R2.
- **The floor**: it looks down (at least 10°) and should always read the same. A **longer** reading, or
  none, is a step down; a **shorter** one, a low thing the lidar passes over. Both stop R2, in every mode.
  *Stops for* sets how high a step and how high a thing, 3 cm each at first (up to 20). Tilting a sensor
  past 30° picks this by itself; you can change it.
- **Calibrate floor**: with R2 **still on a flat floor and nothing in front**, it measures for a few
  seconds and saves that as the normal reading, at once. It refuses if an automatic mode is on or the
  readings jump more than 5 cm. The line under it says what it reads, the two readings that stop R2 and
  whether it is calibrated; until then R2 works it out from the height and the angle. Move or tilt the
  sensor and it asks you to calibrate again. With R2 still, it also warns when the reading drifts.

R2 remembers a step for 30 s, so it does not come back to it while no sensor is looking. In Follow and Come
here it does not forget one within 1 m however long it waits: it stays *blocked* until the person is on its
own side. A false one (a shiny floor) goes away by switching the mode off and on. **One floor sensor in the centre only sees ahead of the centre**: moving along an edge, a
foot can still reach it. Do not leave R2 alone near stairs.

<a id="the-lidar-s-card"></a>

**The lidar's card** also sets the lidar itself:

- **USB**: *Disconnect* stops the motor and unplugs the lidar's USB in software, as if the cable were
  pulled (its driver stops); *Connect* plugs it back and the driver starts again in a few seconds.
  It applies at once, with no Save, and a reboot of the Pi connects it again. The port keeps its 5 V
  (a Pi 4 cannot switch one port off). Needs `setup/install_lidar_usb.sh` run once on the Pi.
- **Motor**: *Always*; *Only with an automatic mode* (R2 standing still is quiet; when a mode starts,
  it waits up to 5 s for the lidar before moving; the motor stops 5 s after the last mode); or *Off*.
- **Scan mode**: the modes the lidar says it has (a C1: *Standard*, 1600 cm; *DenseBoost*, 4000 cm).
  Changing it restarts only the lidar for a few seconds.
- **Upside down**: if it is mounted upside down.
- **Blind sectors**: angles of the lidar's own view to ignore (R2's leg), outlined grey on the map. The
  lidar's coloured fan shows only what it really sees: its field of view minus the blind sectors.
- **Adjust** (next to the blind sectors): with the lidar on R2 and nothing within 50 cm of R2, it finds
  where the lidar sees R2's own body and proposes **points to** and the **blind sector** from it (R2 is
  symmetric: the middle of what hides it is straight behind; the gaps between its legs count as R2).
  If the lidar hangs, tick **upside down** and **Save** first: the lidar measures with the saved
  settings, and the measure cannot tell. With unsaved changes Adjust asks you to Save. While it
  measures a window blocks the console (about a second); then a window shows the proposal. The proposal goes into the card as unsaved changes; check the purple
  area on the map and press **Save**. Anything else within 50 cm of R2 stops it, and it says where.
- The **lidar** line: model, firmware, hardware, health, mode, turns per second and points per turn.
  The C1's speed cannot be changed (it turns at about 10 per second).

**Save** applies at once: ROS moves the sensors and the lidar's cut.

### Setup → Sensors → IMU

![Setup → IMU with a simulated IMU](media/manual/setup-imu.png)

The **BNO085 IMU** in the ROS2 box says how R2 is tilted, where it points and how it is pushed. This tab
sets it up, levels it and shows what it measures. The droid starts the IMU node always: with no board
the pills say **not connected** and the buttons wait.

- **Telemetry** (the same switch as System): **Live** reads only while it is on and the tab is open.
- **Pills**: connected (or simulated), frames a second, checksum errors (wiring or baud rate), port,
  box, and whether it is **levelled**. While it is not level (never levelled, or it reads more than 10° standing still) a red strip under the header of every page says so, with a button to this tab, and R2 starts no automatic mode; the controller drives as always.
- **Live**: the **sphere** is the world seen from R2: sky above, floor below, a line every 10° of
  pitch, the heading round its middle; the arrows are R2 (X red forward, Y green left, Z blue up) and the
  **yellow** one is the acceleration without gravity. Drag it to look from another side. Next to it, R2
  **from the side** (pitch, front down +), **from the front** (roll, left down −) and **from above**
  (heading and how fast it turns); the **tilt** (amber over 10°, red over 20°); the acceleration bars
  with 0 in the middle; the **bump**, the strongest knock of the last second (amber over 6 m/s²); and the
  turn rate of the last 10 s.
- **Setup**: **In use** (off: the node keeps reporting here but gives navigation nothing), the **port**
  (Enter to apply), the **box** standing (board on the floor) or lying (board on the divider), which of
  the board's arrows points to **R2's front**, and **turning left makes heading go up** (untick it if it
  goes down). Each change is saved at once by the IMU node in `~/.config/ros2d2/imu.yaml`.
- **Level here**: with R2 **still on a flat floor**, the tilt the box sits at (about 10°, or upside down
  with the box lying) becomes 0, and is saved. It looks at the last second: if R2
  moved or swayed more than 1°, nothing is saved, the old one stays and a dialog offers **Level again** to
  try once it stands still. A warning
  shows if the levelling does not match the box chosen.
- **Heading to 0**: where R2 points now is heading 0, **until the IMU node restarts** (the chip counts
  heading from when it powers up, so it is not saved).
- **Forget the calibration** (asks first): back to the board's raw tilt.
- **Check it**, the first time: the steps tick themselves as frames arrive, as you tilt R2's front down
  and as you turn it left (if heading goes down it offers **Invert it**); the last one, with the foot
  motors running, you mark with **Done**.

Without the board, `ros2 run r2_imu_bno085 bno085_node --ros-args -r __node:=imu -p simulate:=true`
(stop the droid's IMU node first) shows a pretend IMU, as in the picture. The droid's simulation
(`sim:=true`) reads the real board as always, so it can be seen and levelled there too; nothing in
the simulation uses it.

### Setup → Motion

Every setting of how R2 drives on its own (`nav.yaml`; what each does is in
[Navigation](#navigation)), one card per group in the list on the left, plus **Map and route** (see
[Map and route](#map-and-route)). Each card shows its basics; the rest are under **Advanced (n)**,
folded, and its **?** shows the help:

| Group | Basic (shown) | Advanced (folded) |
|---|---|---|
| Safety circle | safety circle, slow down from | circle watched ahead, half the body width, arrived within |
| Speed | top speed, top turn, acceleration | slowing down, real braking, turn acceleration, drive power cap, turn power cap |
| Blocked (Go to a point, Patrol) | when blocked, may back up | give up after, wait for the way, back up, backing-up speed, a try after, clear for |
| Go forward | search turn speed, room to turn | free to leave, search when gap beyond, boxed in under, stuck after, wait before backing up, keep to its side, wait for something that appears |
| Patrol and Free roam | top speed, Patrol radius | new course every, from, … to, course change, from, … to, stops to look, looks round for, from, … to, says hello to a face from, hello lasts up to, no new hello for, turns away after, back towards the start ± |
| Explore | top speed, how far from the start, time limit | all seen: back to the start |
| Sensors | smooth the distance sensors | remember what only the sensors saw |

A slider applies at once (try it in the simulator); **Save** keeps every group in
`~/.config/ros2d2/nav.yaml`; **Defaults** brings that card's group back to the package's values (it
asks first). A group with changes not saved shows **●** in the list, and its card says how many
(**● 2 unsaved changes**). `setup.html#motion` opens it.

<a id="drive-calibration"></a>

**Drive calibration** teaches the automatic modes how you like R2 to move, and how much power
your motors need on your floor. You drive with the controller; R2 does not move by itself here. Drive with room all round.

![Drive calibration: the twelve tests of a floor, one of them with its drawing and what was measured, and the settings of now and the new ones](media/manual/setup-motion-drive.png)

1. **New floor**: give it a name (Garden, Home, Event…). Each floor keeps its own tests.
2. Pick a test, press **Record**, do what it says and press **Done**. There are twelve: standing still, a slow start,
   your normal pace, turns on the spot, curves, and going back.
   A moving drawing shows the way on the floor and where the stick goes. While it records you see the speed, the turn and
   the power live, and what the test expects: a green tick once it is seen, a grey circle while it is missing and a red
   cross if it is not what was asked.
3. You see what was measured. **Happy with this?** **Keep** it or **Record again**; if there was one already, the two
   show side by side. A test that is not good enough says why (too short, to the other side…). Any test can be recorded
   again another day.
4. **Settings from** *the floor* shows the settings of now and the new ones. **Apply** uses them at once and keeps them; **Undo**
   brings back the ones before. Beside the floor it says *In use* when its settings are the ones of now. Tests you skip leave their settings as they are.

**R2 starts no automatic mode until it is calibrated**, as with the IMU not level: every droid has its own motors, weight and
floor. A red strip under the header of every page says so, with a button to this page, and the controller drives as always. It counts
as calibrated when all the tests are kept and applied; if some setting is still not measured, **Apply** says how many. The
simulator needs no calibration.

**Edit by hand** is for advanced users and only shows once R2 is calibrated: the eleven settings in use, each with its limits.
It is at your own risk: nobody has measured those values on your droid, and a wrong one can make R2 move too fast, in jerks or stop late.
Change one at a time, a little, and try it in a clear place, away from people, with the controller in hand. **Undo** takes back the last change.

It never changes the distances R2 keeps from people and things, nor the Mega's own limits. It needs the lidar, the IMU
and the Mega printing its motor lines (`SHADOW_VERBOSE`). After Apply, try it in a clear place with the controller in hand.
`setup.html#motion/drive` opens it.

<a id="saved-settings"></a>

**Saved settings** (the last one in the list) keeps how R2 moves under a name, to go back to it if the new settings are
worse: everything in Motion and what the drive calibration set.

![Saved settings: one saved, in use now](media/manual/setup-motion-saved.png)

- **Save as…** keeps the settings of now (*Garden, good*). Save the ones that work before trying others.
- **View** shows everything it has, without using it, beside the settings in use now; choose any other at the top to compare the two.
  What differs is in amber, and *Only what is different* hides the rest.
- **Apply** shows first what changes, from the value of now to the saved one, and then uses them at once. The settings of
  that moment are kept as *Before the last load*, so there is always a way back.
- *In use* marks the ones that are the same as now; the rest say how many settings are different.
- **Edit by hand** applies them and opens them in Drive calibration to edit (see its warning above).
- **Repeat tests** applies them and opens Drive calibration on a floor with their name: record again only the tests you want and
  **Apply**; the settings of the tests you leave out stay as they were. Then **Save…** with the same name replaces them.
- **Export** downloads one as a file, to keep a copy outside the Pi or take it to another. **Import…** adds one from a file to the
  list; nothing changes until you **Apply** it. It asks if the file is from this same droid: with another droid's settings, R2 counts as
  not calibrated and starts no automatic mode until you do the calibration.

The ones of our own droid are in [`setup/droids/nandomadrid-r2d2.json`](setup/droids/nandomadrid-r2d2.json), as an example.

Some settings (the body's measures, the sounds, the map's) are only read when ROS2D2 starts: if one of them changes, it says
so. Nothing is loaded while an automatic mode drives. They stay on the Pi, in `~/.config/ros2d2/saved/`.
`setup.html#motion/saved` opens it.

### Setup → Modes and controllers

![Setup, Modes](media/manual/setup-modes.png)

The column on the right (Colour to follow, Come here, Gestures, Remote and phone) shows one section at a
time: click a title to open it, the others fold; the page remembers the open one.
The list of modes on the left works the same way: one mode shows its drawing (what it does), the
others are one line, name and combination; click a mode's name to open its drawing. Under Gestures,
each gesture is one line with its icon (hover it for the full description), in two columns; the
explanations of Come here and Gestures are behind their *How it works*.

Each automatic mode starts with its own **controller combination**; pressing it again switches the
mode off, and touching the stick takes the control back at once. Only the combinations ShadowMD Lite
leaves free are offered (arrow + L3 of the other Nav, Dome arrow + L2, + L2 + Cross or + L2 + Circle,
and Foot PS + L2), so a mode steps on none of Shadow's actions; a mode that already has one of
Shadow's keeps it, marked, with a warning to pick a free one. *Dome PS + L2* is face tracking and
cannot be given to a mode.
*Go to a point* is for the simulator only: to try the sensors' layout before building it (without
wheel encoders, on the droid its position drifts). *Patrol* and *Free roam* are the slow stroll looking
at people (see [Navigation](#navigation)). *Explore* maps the place, and needs the map on. Free roam and
Explore have no combination until you give them one.

At the top, **Foot Nav PS + L2 starts**: the mode PS + L2 on the foot controller starts, one icon per
mode (hover one for its name), and **Stop** (see [Navigation](#navigation)).

<a id="remote-and-phone"></a>

**Remote and phone** (under the colour): how far the virtual Navs' sticks go (15 to 100 %, 20 % by
default; below 15 % the foot stick would stay inside ShadowMD's dead zone), the phone's guest mode, and the link to the phone view. Saved as soon as it changes
(`remote.yaml`).

| | |
|---|---|
| ![Go to a point](ros2_ws/src/r2_web/www/img/modes/goto.svg) | ![Go forward](ros2_ws/src/r2_web/www/img/modes/forward.svg) |
| ![Patrol](ros2_ws/src/r2_web/www/img/modes/patrol.svg) | ![Follow a colour](ros2_ws/src/r2_web/www/img/modes/follow.svg) |
| ![Free roam](ros2_ws/src/r2_web/www/img/modes/free.svg) | ![Come here](ros2_ws/src/r2_web/www/img/modes/come.svg) |
| ![Gestures](ros2_ws/src/r2_web/www/img/modes/gestures.svg) | ![Explore](ros2_ws/src/r2_web/www/img/modes/explore.svg) |

<a id="follow-a-colour"></a>

**Follow a colour**: wear something of a clear colour, **click on it in the camera picture** and
check how much of the picture it matches (the matches are painted magenta). Its sliders set how
close a colour must be, the distance to keep, the top speed and how long it searches when it loses
the colour. With the ESP32-P4 dome camera (`firmware/r2_domecam_p4`) the camera finds the colour
itself while R2 follows it, so no video goes over the WiFi; with other cameras the Pi finds it in
the video, as before. If the camera misses the colour for a moment (up to 1 s) R2 keeps after the
lidar points where the person was (state *tracking*). Lost for longer, it stops, turns its body
towards where it last saw them and looks round with the dome, that side first. Anything inside its
safety circle ahead, even off to a side, stops it, as in the other modes.

The tab has three columns: the modes, each with its combination and a small picture of what it does;
the camera picture to click the colour on; and the colour's settings.

<img src="media/manual/setup-modes-come.png" alt="Setup, Modes: the Come here card" width="460">

<a id="come-here"></a>

**Come here**: stare at R2 and he comes to you. It needs the ESP32-P4 dome camera (`firmware/r2_domecam_p4`),
the only one that says whether a face looks straight at it; the console draws those faces' boxes in
blue in the camera picture. When someone has stared for *stare time* (2.5 s by default) without moving
(*how still the stare must be*), R2 turns his body towards them, lines the dome up, checks with the
lidar that there is somebody where the face says (a miss sends him back to waiting; look away and
stare again to call him once more) and drives up to stop *stops in front of you* (100 cm) from them,
never faster than *max speed* (30 cm/s). He ignores anyone farther than *farthest he answers* (400 cm)
and, once he has arrived, waits *wait to be called again* (5 s) before he will answer another stare.
If he loses you on the way he searches with the dome for *search time* and stops; if something keeps
him from getting to you for 10 s (blocked, a sensor lost) he gives up the same way, and you have to
look away before you can call him again. When Come here starts, the camera goes back to faces and
gets how straight a face must look to count as staring: `frontal_tol` in `modes.yaml` (File tab;
0.05-0.5, 0.25 by default, lower is stricter). If the dome's angle stops arriving for more than 1 s
he ignores the faces and the card says *no dome angle*. Like every mode it
starts only from the controller: Come here has no combination until you give it one (or pick it in
*PS + L2 starts*), and touching the stick takes the control back at once. The sound settings
(starting, stopping, called, arrived, lost) are in `modes.yaml` (File tab). While it is on, the card
says what it is doing (*waiting for someone to stare*, *turning to you*, *coming*, *arrived*, *lost you*),
and so does the Navigation page under the nav state. Safety does not change: the safety circle,
braking and the floor sensor work as in every mode and R2 never reverses.

<a id="gestures"></a>

**Gestures**: R2 reads hand gestures and each one does what you give it, once. It needs the ESP32-P4
dome camera: in this mode the camera looks for faces at full size and, beside the biggest face, for
hands and their gesture (*one*, *two*, *three*, *four*, *five* (open palm), *like* (thumb up),
*dislike* (thumb down), *ok* and *call* (thumb and little finger)), so raise your hand **beside your
face**; with no face in the picture no gesture counts. Hold the gesture for *hold the gesture* (0.7 s):
R2 plays the *recognised sound* (empty: none) and does the action once. To do it again, lower your
hand for a second or change gesture; after an action he waits *wait after an action* (2 s). When the
mode starts, a gesture you are already holding does not count: lower your hand first.

In the card's table each gesture gets **nothing**, **Come here** (R2 comes to the face beside the hand,
with all of Come here's checks and settings; when he arrives or loses you he listens for gestures
again), a **controller combo** (pressed on the virtual Navs as the Remote's Shortcuts do; only the
MarcDuino ones are offered, never a combo that starts a mode nor the Gestures mode's own, so no gesture moves R2 except Come here)
or a **MarcDuino command** (sent to the Mega as typed, e.g. `S1:$12`, even if it is on no combo).
*call* starts as Come here and the rest as nothing. A combo needs a Nav (real or the Remote's) on
the controller it uses, and is not pressed while the Remote window is driving (the card says *pad
busy*); if you touch the real Nav in the middle of the combo, the Mega cuts it and the card says
*cut: the real Nav was used*. While R2 is coming because a gesture called him, the line says *Come
here is on its way*. While the mode is on, the card and the line under the camera's picture in *Cameras* say what
it sees (*holding like 0.4 / 0.7 s*, *done like -> md:S1:$12 · lower your hand to do it again*, *no
face*); the picture shows each hand in a purple box with its gesture. The Mega needs ShadowMD Lite
with the gestures mode: an older one refuses the mode's combination and the Mega bridge logs
*update the Mega firmware* (Explore needs a newer one still). How far from R2 a gesture still works is to be measured on the droid.

### Setup → System

![Setup, System: the Pico board live (readings, LEDs and its display), the telemetry and the Mega log](media/manual/setup-system.gif)

Two cards: on the left, what the Pi finds and the Pico board, live; on the right, one block per part
(the Raspberry Pi, the Pico board and each dome camera) with its telemetry, and a button that opens
its details and settings in a window of their own.

<a id="what-the-pi-finds"></a>

**On top, what the Pi finds**: a strip with the Mega, the Pi, the lidar, the Pico board and each
camera, green when found and grey when not, joined by the USB cables (green when both ends are
there). Sabertooth, SyRen, MarcDuino and the controllers do not show: the Pi cannot see them.

<a id="the-pico-board-live"></a>

**The Pico board, live** (Pico firmware 0.3.0 or newer): a copy of the real board,
to scale and with each part where it is on the PCB: the connectors, the Pico, the DISPLAY button and
the 0.96" display on its module, at its real size. While the display shows one sensor, its
connector gets a yellow frame and an arrow points at it (on the *all* screen, every connector
with a sensor), so the DISPLAY button's steps are easy to follow. Each connector's LED lights and
blinks as the real one, with the sensor's reading beside it; the Pico's own green LED too (blinking until
the Pi is there, then steady: Pico firmware 0.4.1); the
display shows the real display's picture, pixel for pixel. The **DISPLAY** button works like the
real one: a click is a press, holding it 3 s turns the display off (a bar fills while you hold).
The button's cycle: logo → every sensor → VL1 … US5 → IMU → every sensor (Pico firmware 0.4.0). The
IMU page shows the BNO085's pitch, roll, heading, turn rate and tilt, with a tilt bar, sent by the Pi
while it shows; without the IMU it says NOT CONNECTED. *IMU* is in the screen picker too.
Press the real button and the copy follows. PWR lights when an HC-SR04 answers (they need its 5 V);
with none answering it shows dashed, as the Pico cannot tell. The board only sends this while this
tab is open.

![Setup, System: telemetry](media/manual/setup-system-telemetry.png)

<a id="how-busy-each-part-is"></a>

**Telemetry** (the green switch): how busy each part is, read only while it is on and this tab is
open. The gauges are always there: **in colour** while it is on, **grey** with the last values (or
empty) while it is off. Each value is a ring with its colour ranges (green, amber, red), filled up to
the value in its range's colour; hover it for the range seen and the limits. **every** sets how often
it is read (1 to 30 s; the Pico is still asked every 2 s so it keeps sending).

- **Raspberry Pi**: free SD, free RAM, CPU (and each core) and temperature, with its normal, warm and
  throttling zones; a voltage warning shows under them. **Switch to simulation** / **Switch to real
  droid** changes what ROS2D2 runs; the same button is in Advanced → Simulator (it asks first, not while an automatic mode drives; ROS2D2
  restarts, about 30 s; in the simulation the IMU is still the real board, so it can be levelled there).
  **Restart** and **Shut down** (each asks
  first; not while an automatic mode drives; the lidar's motor stops first): after Shut down, wait
  until the Pi's green LED stops blinking (about 20 s) before cutting the battery, never cut it with
  the Pi on (the microSD can get damaged). To switch it on there is nothing to do: it
  starts again on its own when the power comes back. Needs `setup/install_power.sh` run once on the Pi. **Details**: its name, how long it has been
  up, its addresses (cable and R2's WiFi), the system and ROS 2 versions, the software version, and
  **R2's WiFi**: R2's own access point (the one the dome camera joins) picks the quietest of channels
  1, 6, 11 and 13 each time it starts; a bar per channel shows how busy it is (green clear, amber busy,
  red very busy; ● the one in use). **Check now** looks again without dropping anything. A scan
  misses some noise, so **Test the channels** puts the access point on each channel in turn, pings
  the dome camera on each and stays on the one that loses least (about 2 minutes, the cameras drop
  meanwhile); a bar per channel shows the % lost and the ms. From then on the access point starts on
  that channel, and at every start the Pi checks it with the camera and runs the test by itself if it
  loses more than 2 %. Run it again when R2 arrives somewhere new (an event). Needs
  `setup/install_wifi_channel.sh` run once on the Pi.
- **Pico board**: each core's load, the I2C bus and the chip temperature. **Settings**: whether it
  is connected, its firmware, how long it has been up, the readings per second of each sensor, and
  - **its settings**: how long the board's display stays on, its brightness and when its LEDs light
    (*only with the display on*, *always on*, *on, only the ones connected*, *always off*, *only the
    ones failing*); turn the display on (showing the screen you pick) or off; *Identify* makes a
    connector's LED blink;
  - **its firmware**: *Check for update* asks GitHub; *Flash firmware* downloads, builds and flashes
    it from the Pi (a few minutes; not while an automatic mode drives); the window stays open with a
    progress bar until it says it is done. If the copy fails, *Retry* copies it again without building.
- **Each dome camera** (each network camera in cameras.yaml, asked by the Pi): chip temperature, how
  busy each core is (core 0: WiFi and web; core 1: the face or colour finder) and the WiFi signal.
  **Details**: how long it has been up, how many times it has started and why it last did (a
  *crash*, *watchdog* or *brownout* shows in red), how many times the WiFi dropped and why, how fast
  it answers, what it is finding and how often, its clients, memory and firmware (and the partition it
  runs from: *on trial* just after an update). A camera with older firmware shows only part of it.
  **Update firmware** (ESP32-P4 camera): build `firmware/r2_domecam_p4` on a computer, press it and pick
  `build/r2_domecam_p4.bin`. The Pi sends it to the camera over R2's WiFi; the camera checks it,
  restarts into it (about half a minute without faces) and, if the new firmware does not get back
  onto the WiFi, goes back to the one it had. Not while an automatic mode drives. The first time the
  camera needs it by USB (`firmware/r2_domecam_p4/README.md`).

  <img src="media/manual/setup-system-camera-firmware.png" alt="A dome camera's Details: its firmware and Update firmware" width="560">


The Pico's rings include the **memory** it uses (its firmware from 2026-12-19 on; an older one shows
–, never an error). Under the blocks, the **Mega log**: everything sent to the Mega (→) and its
answers (←), with *Pause* and *Clear*; it is followed only while System is open.

### Setup → Runs

Every automatic mode is recorded from the moment it starts until it stops, by itself: there is
nothing to switch on. **Runs** (`setup.html#runs`) lists them, newest first: when, which mode, how
long, how far, how big, and **why it ended** (you took the stick, switched off with the button, the
Mega was disconnected, another mode started, or the navigation's own reason). *sim* marks a run in
the simulator and *kept* one you keep. When a mode ends, Live says **Run saved — Setup → Runs**.
A long run shows how much of it has come while it loads.

![Setup → Runs: the calendar and the list, and a real Go forward of 196 m in 13:42: the graphs, the map R2 saw with his path, what the navigator decided at the cursor and the list of what happened](media/manual/runs.png)

**Find runs**, beside the list, is there for when there are many:

- **The calendar** shows how many runs each day has, greener the more there are. The arrows change the month. Click a day
  to see only its runs, and click it again to see them all.
- **Distance** (metres) and **Time** (minutes): the least, the most, or both. They add to the day picked, and the calendar
  counts only the runs that fit.
- **Sort by** date, distance or time, either way round.
- **Clear** takes the day and the limits away. A click on **Find runs** folds the calendar and the limits and makes the
  panel narrow, to leave more room for the graphs.

The list of runs and **What happened** fold to the side, like the panels of Sensors (the arrows in their title), to give
the graphs and the map more room; the browser remembers it.

Two bars share out the room: one between the graphs and the map, the other between the map and the decision under it.
Drag them; a double click puts them back. The browser remembers this too.

The newest run opens by itself; pick another one to open it. Everything follows **one cursor**: move the mouse over the graphs to look,
click to pin a moment, **←** / **→** step one sample, and **Play** (1x or 2x) runs the run in real time.
The **What happened** list goes along with it: it scrolls to what was happening at the cursor and marks it.

![The same run with Find runs folded: what the navigator decided and every order sent to the feet go along with the cursor](media/manual/runs-list.png)

![Runs with both panels folded and the map zoomed in: more room for the graphs and the map](media/manual/runs-zoom.png)

- <a id="the-run-from-above"></a>**From above**: the map R2 has been seeing up to the cursor (grey), its whole path (green), R2 at the cursor (yellow: where it faces; dashed red:
  the safety circle) and the lidar points of the scan nearest that moment, drawn where R2 was when it was
  taken (the summary keeps one a second). Runs recorded before this view say so.
  Drag to move it and turn the wheel to zoom; **Whole run** (or a double click) shows it all again. Zoomed in, **Play**
  keeps the zoom and follows R2; drag while it plays to look somewhere else.
- <a id="the-decision"></a>**The decision**, under it: the time and the navigator's state, its reason in words, **who stopped R2** with a
  link to that sensor's settings, the speed and
  turn it chose against what R2 did, and a table of every distance sensor: **Raw** (what it read),
  **Filtered** (what the navigator believed) and **Stops at** (where that sensor stops R2; *never* for
  the lidar, which stops it through the safety circle; for a floor sensor, the two readings:
  below the first, something low; above the second, no floor). **Bold**: the one that stopped R2.
  **Red**: a sensor reading inside the safety circle (floor sensors never). Older runs have no
  filtered value nor stop distance.
- **The strip** above the graphs: each decision of the navigator as a segment, stops in red and searching for a way out in amber; hover
  gives its reason, a click puts the cursor at its start: what the sensors read just before it
  decided.
- <a id="the-graphs"></a>**The graphs** share one time axis: **Speed** (what the navigation asked, blue, and what the lidar
  measured, orange), **Turn** (asked and what the IMU measured), **Motor units** (drive and turn sent
  to the feet), **Distance ahead** (the lidar's nearest point within ±30° and the nearest distance
  sensor) and **Sensors (raw)**, one curve per sensor with the safety radius dashed; click a sensor's
  name to hide or show its curve. A gap in a line is a moment with no measure (for example the
  lidar's odometry missing), not a zero.
- <a id="what-happened"></a>**What happened**, on the right (below on a narrow screen): the navigation's states and reasons, its stops, the loops' warnings, what
  went to the Mega and its AUTO and ERR lines, and the end. The events near the cursor light up; a
  click puts the cursor on one.

- <a id="run-in-lichtblick"></a>**Open in Lichtblick** opens the run in this computer's Lichtblick app, read from the Pi (nothing to download).
  It needs the same setup as [Live's button](#r2-live-in-3d-in-lichtblick); if nothing opens, a window says what is missing.
- **Download bag** saves the whole recording (`.mcap`): replay it on a PC with
  `tools/replay_run.py` ([how](tools/README_replay.md)), or open it in [Lichtblick](https://github.com/lichtblick-suite/lichtblick) (free, no account): [how, and how it helps tune the navigation](tools/lichtblick/README.md).
- **Keep** saves a run from the clean-up; **Unkeep** gives it back.
- **Delete** removes it from the Pi (it asks first; it cannot be undone). The run being recorded
  cannot be deleted.

<a id="time-and-distance-by-itself"></a>

**By itself** (at the top): how long and how far R2 has driven by itself, all together and by mode, with the
longest run. Runs deleted since still count; the simulator's do not. The distance comes from the lidar's odometry.

<a id="how-many-runs-are-kept"></a>

**Keep the newest … runs, at most … GB** (over the list): how many the Pi keeps, 50 runs and 5 GB at
first; whichever is reached first counts. After each run the older ones go by themselves; kept runs do not
count and are never removed. Beside it, what they take now. If a lower limit means deleting runs, **Save**
first says how many and from when, and does nothing if you cancel. With less than 2 GB free on the card nothing is recorded.

### Setup → Goals

![Setup → Goals: the totals, the trophies won, how much is missing for the next ones, the records and the days](media/manual/goals.png)

At the top, all he has driven by himself: time, distance and runs. Under it, the trophies he has won. Each one is for **one run**, from switching the mode on until it ends, with
nobody touching the controller: by time (1, 3, 5, 10 and 15 minutes) and by distance (10, 25, 50, 100 and 250 m). A won
one says when, and in which run; the next one says how much is missing.

Below, the **Records** (all the modes and each one) and the **Days**, the newest first. Click a value to open its run in
Runs, while its recording is still on the Pi. The trophies stay also when the old recordings go: the Pi keeps a line for
each run in `~/r2_runs/log.json`. Runs in the simulator do not count. `setup.html#goals` opens it.

### Setup → Advanced

Two parts, with the switch at the top: **File** (`setup.html#advanced/file`, the old `#file`) and
**Simulator** (`#advanced/sim`).

<a id="the-settings-file"></a>

**File**:

![Setup, File](media/manual/setup-file.png)

The settings of the last tab you used, as text (`sensors.yaml`, `modes.yaml`, `cameras.yaml`...).
You can edit them here or by hand on the Pi (`~/.config/ros2d2/`): both edit the same file. **Save**
checks the file first and does not save a broken one. The console shows every distance in cm, cm/s and cm/s²
(the IMU keeps m/s²), but the files keep metres, as ROS does.

<a id="the-simulator"></a>

**Simulator**: only while ROS2D2 runs the simulator (switch it in [System](#setup--system)); on the
droid it says so and shows nothing else. The simulated room from above, where a click on the floor
sends R2 there and an obstacle can be dragged, removed (Delete, or right-click) or made to wear the
colour; *Room* (*A step down (10 cm)* tries the floor sensor), *Reset room*, *Cancel goal*, the objects to add (chair leg, box, person, low box), the
simulated controller (*Take control*, a touch of the foot stick; *PS + L2*), and each sensor's reading
with its **on / off** switch (see *Only in simulation* in [Navigation](#navigation)).
