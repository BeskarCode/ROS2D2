# r2_sim

*En castellano: [README_es.md](README_es.md)*

A simulator to try the modes and the console without the droid, and without risk: a room with
obstacles, a pretend R2 and a pretend Mega.

```
ros2 launch r2_bringup dome_tracker.launch.py sim:=true
```

| Node | What it does |
|---|---|
| `sim_world` | The room. R2 moves with what the **real** Mega bridge sends to the fake Mega (`ROS:FOOT:`, each lasting 0.3 s as on the Mega), and its pretend lidar and distance sensors (with noise) publish on the same topics as the real ones: `/scan_raw`, `/range/<name>`, `/odom`. Rooms, obstacles and a person wearing the colour to follow are edited from the console's Navigation page |
| `fake_mega` | A pretend ShadowMD Mega on a pty: it answers the ROS2D2 protocol like the firmware (`ROS:AUTO`, `ROS:TRACK`, `ROS:BIND`...) and its controllers are pretend too (the console's mode buttons) |

The navigation runs exactly as on the droid: only the world around it is pretend.

## Why not Gazebo

[Gazebo](https://gazebosim.org/) is a very good simulator, and for many robots it is the one to use. It does not fit
what we do here.

It pays off when you design the robot: you choose where the lidar goes, the sensors, the motors and the weight, and try
them before building. ROS2D2 starts from the other end. The droid is a replica of R2-D2, already built, and what its
builder has is reused: the body, the feet, and the Mega with a fork of Shadow MD.

ROS2D2 is not made for one R2 only: it is meant to be reused in many, and no two are the same:

- **Weight**: it depends on what the droid is made of (aluminium, wood, printed plastic, or a mix) and on what is
  inside, and so does how the weight is spread.
- **Motors**: each builder uses their own, with their own gearing, wheels and motor drivers.
- **Way of driving**: the speed limits and the ramps are set on each droid, to its builder's taste.

And a good model is a lot of work: measuring the parts, weighing the whole droid, how that weight is spread, the motors, the
friction of the wheels, and then adjusting it all until it moves like the real one. Ours would not be right for yours, so each
builder would have to do that work again, for a droid that is already there to try things on.

What is the same in all of them is how the modes decide, the safety stops, the console and what is sent to the
Mega. That is what this simulator tests, with the **real nodes** and on the Raspberry Pi itself, with nothing else
to install: it is switched on from the console, and the obstacles are moved in the browser.

It does not say how a droid really brakes or slips. Grip, how the motors answer under load or how much the wheels
slip cannot be measured by hand, and they change with every floor. Without them any physics is only a rough guide.
That is adjusted on each droid, on the floor and with its own recordings.

For that we are working on something simpler: a **calibration mode**. You drive your droid with the controller through a
few guided tests, and ROS2D2 measures how it answers and works out its settings, so there is no model to make. It is
built but not tried on the droid yet, and it will come here once it is.

We have not looked into Gazebo in depth. If you feel like making a model of your droid, tell us and we will try it.
