# r2_nav

*En castellano: [README_es.md](README_es.md)*

The automatic modes and the odometry. Nothing here moves R2 on its own: a mode is switched on only
from the controller (the combination given to it in Setup → Modes), and the Mega stops the feet if
the Pi goes quiet or the stick is touched.

| Node | What it does |
|---|---|
| `navigator` | **Go to a point** (towards `/nav/goal`), **go forward** (straight on, looking for a way out when boxed in) and **patrol** (round the route on `/nav/patrol`). It steers round what the lidar and the distance sensors see, stops at a safety circle, backs up, turns or waits when blocked, gives up after a few tries, and plays a sound on each event |
| `follow` | **Follow a colour**: drives the feet and the dome after the colour marker (`/marker`, from `r2_vision`), keeping its distance; stops when it loses it. Also **come here**: when someone stares at the dome camera (the same face, still and looking straight at it, for `stare_s` seconds), it turns the body towards them, brings the dome to the centre, checks with the lidar that someone is there and comes to stop in front of them at `distance`, with the same safety as follow a colour |
| `dead_reckoning` | Odometry without wheel encoders: what really went to the Mega, plus the IMU's heading and the lidar's odometry (`rf2o_laser_odometry`) when they are there. Not used in the simulator, which has its own |
| `run_recorder` | **The run history**: every automatic mode recorded, by itself, from the moment it starts until it stops, as a ROS bag (MCAP) in `~/r2_runs/<YYYYMMDD-HHMMSS_mode>/`, with a `summary.json` the console shows in Setup → Runs. The topics are in `config/recorder.yaml` (`~/.config/ros2d2/recorder.yaml` replaces any key). Keeps the newest 50 runs and at most 5 GB (runs marked Keep never go); records nothing with less than 2 GB free. Its own process, so a slow card never holds up the navigation |

`nav.launch.py` runs `navigator`, `follow` and `wander` together in one process (the `nav` executable,
`ros2 run r2_nav nav navigator follow wander`): one Python instead of three, about 70 MB less on the
Pi. Each node keeps its own name, parameters and topics; `dead_reckoning` stays apart.

The modes only drive where a sensor looks, and a sensor that stops answering counts as "something
there", never as "the way is clear".

| Topic | |
|---|---|
| `/foot/cmd_vel` (out) | the feet, 10 Hz with acceleration ramps; the Mega bridge sends it as `ROS:FOOT:` |
| `/dome/speed_cmd` (out) | the dome, while following a colour or in come here |
| `/mega/command` (out) | the sounds of the events (`S1:$..`) |
| `/nav/state`, `/follow/state`, `/come/state` (out) | JSON for the console's Navigation page |
| `/scan`, `/range/<name>`, `/odom` (in) | what it sees and where it is |
| `/cameras/<camera>/faces`, `camera_info`, `/dome/angle_estimate` (in) | come here: the faces the dome camera (ESP32-P4, `camera` in modes.yaml) finds, with whether each looks straight at it, and the dome's angle |
| `/r2/auto_mode`, `/r2/mode` (in) | from the Mega bridge: whether a mode is on, and which |

```
ros2 launch r2_nav nav.launch.py
```

Settings: `config/nav.yaml` (speeds, safety circle, tries, sounds; edited in Navigation → Settings)
and `config/modes.yaml` (each mode's combination, the colour to follow and come here's stare time and distance; Setup → Modes). The logic
of each mode is in plain Python (`nav_core.py`, `patrol.py`, `follow_core.py`, `come_core.py`, `odometry.py`),
tested with pytest and in the simulator (`r2_sim`).
