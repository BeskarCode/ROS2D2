#!/usr/bin/env python3
# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Replay a recorded automatic run on a PC, without ROS: what would R2 have decided with other
settings? (Setup -> Runs -> Download bag gives the .mcap.)

    pip install mcap mcap-ros2-support pyyaml numpy
    python tools/replay_run.py run.mcap                       # the package's nav.yaml and sensors.yaml
    python tools/replay_run.py run.mcap --nav my_nav.yaml     # other navigation settings
    python tools/replay_run.py run.mcap --sensors sensors.yaml --csv out.csv

Every tick the navigator recorded (/nav/state) is decided again by nav_core with the given settings
and set beside the recorded one. See tools/README_replay.md for how to read the report."""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "ros2_ws", "src")
for _p in ("r2_nav", "r2_sensors", "r2_sim", "r2_shadow_bridge"):
    sys.path.insert(0, os.path.join(SRC, _p))

NAV_DEFAULT = os.path.join(SRC, "r2_nav", "config", "nav.yaml")
SENSORS_DEFAULT = os.path.join(SRC, "r2_sensors", "config", "sensors.yaml")
INSTALL = "pip install mcap mcap-ros2-support"


def read_mcap(path):
    """(topic, log time s, dict) for every message, in time order."""
    try:
        from mcap.reader import make_reader
        from mcap_ros2.decoder import DecoderFactory
    except ImportError:
        sys.exit(f"replay_run needs the mcap reader: {INSTALL}")
    from r2_nav.run_summary import msg_to_dict
    with open(path, "rb") as f:
        reader = make_reader(f, decoder_factories=[DecoderFactory()])
        for _schema, channel, message, decoded in reader.iter_decoded_messages(log_time_order=True):
            yield channel.topic, message.log_time / 1e9, msg_to_dict(decoded)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("bag", help="the run's .mcap (Setup -> Runs -> Download bag)")
    ap.add_argument("--nav", default=NAV_DEFAULT, help="nav.yaml to replay with (default: the package's)")
    ap.add_argument("--sensors", default=SENSORS_DEFAULT, help="sensors.yaml of the droid (default: the package's)")
    ap.add_argument("--csv", help="write every tick here")
    a = ap.parse_args(argv)
    msgs = list(read_mcap(a.bag))
    from r2_nav.nav_core import parse_nav
    from r2_nav.replay_core import differences, replay
    from r2_sensors.config import load_sensors
    with open(a.nav, encoding="utf-8") as f:
        cfg = parse_nav(f.read())
    rows = replay(msgs, cfg, load_sensors(a.sensors))
    modes = sorted({m[2].get("data") for m in msgs if m[0] == "/r2/mode" and m[2].get("data")})
    print(f"{os.path.basename(a.bag)}: mode {', '.join(modes) or 'none'}, {len(rows)} navigator ticks replayed "
          f"with {os.path.basename(a.nav)}")
    if not rows:
        print("nothing to compare: no navigator tick in this run (follow, come here and gestures are not replayed)")
    diff = differences(rows)
    if diff["diverged_at"] is None and rows:
        print("same decisions all along")
    for s in diff["spans"]:
        print(f"  {s['start']:6.1f} s - {s['end']:6.1f} s: {s['what']}")
    if diff["diverged_at"] is not None:
        print(f"from {diff['diverged_at']:.1f} s on R2 would have moved differently: the recording no longer "
              "shows what it would have met, read what follows as a hint")
    if a.csv:
        with open(a.csv, "w", encoding="utf-8") as f:
            f.write("t,rec_state,new_state,rec_v,new_v,rec_w,new_w,why\n")
            for r in rows:
                why = str(r["why"]).replace('"', "'")
                f.write(f'{r["t"]},{r["rec_state"]},{r["new_state"]},{r["rec_v"]},{r["new_v"]},'
                        f'{r["rec_w"]},{r["new_w"]},"{why}"\n')
    return 0


if __name__ == "__main__":
    sys.exit(main())
