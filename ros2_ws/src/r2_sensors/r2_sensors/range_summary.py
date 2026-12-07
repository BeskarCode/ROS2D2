# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Every distance sensor's newest reading in one small JSON, for the web console.

The console showed the readings by subscribing to each /range/<name> through rosbridge: 9 sensors
came to ~105 messages a second, and rosbridge receives and deserializes every one of them (in
Python) even when the page throttles them, ~20 % of a Pi 4 core with only a tab open. Whoever
publishes the readings (pico_bridge on the droid, sim_world in the simulator) also sends

    /ranges   std_msgs/String   {"tof_front": 0.432, "sonar_left": null, ...}   10 a second at most

and only while somebody subscribes. null = nothing in range (inf, as rosbridge sends it); a sensor
without a reading in the last second is left out, so the console sees it go quiet as before.
"_stamp" is when it was made (Pi wall clock, s): the console only shows current readings, and a
summary held up on the way (rosbridge falling behind) must not look current.
The navigator and the other nodes keep reading /range/<name>.
"""
import json
import math
import time

EVERY = 0.1        # s: at most 10 summaries a second
MAX_AGE = 1.0      # s: an older reading is left out


class RangeSummary:
    def __init__(self, every=EVERY, max_age=MAX_AGE):
        self.every, self.max_age = every, max_age
        self.latest = {}          # name -> (metres or inf, time)
        self.sent_at = None

    def put(self, name, metres, now):
        self.latest[name] = (metres, now)

    def due(self, now):
        return self.sent_at is None or now - self.sent_at >= self.every

    def json(self, now, wall=None):
        """The summary now (and it counts as sent); wall: the Pi's wall clock for "_stamp"."""
        self.sent_at = now
        out = {}
        for name, (r, t) in self.latest.items():
            if now - t <= self.max_age:
                out[name] = None if math.isinf(r) else round(r, 3)
        out["_stamp"] = round(time.time() if wall is None else wall, 3)
        return json.dumps(out, separators=(",", ":"))


def publish_if_due(summary, pub, now, make_msg):
    """Publish a summary when one is due and somebody listens; returns True if it went."""
    if not summary.due(now) or pub.get_subscription_count() == 0:
        return False
    pub.publish(make_msg(summary.json(now)))
    return True
