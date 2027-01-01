# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""Placing R2 on a saved map, step by step (pure: no ROS; locate_node feeds it and does what it asks).

    waiting -> searching -> offer -> confirming -> placed
                         -> not found (under 60 %: no place is offered; a person marks it, or turns R2 round)
    turning (by hand, with the controller) -> searching        find, turn and place can be ordered at any time

R2 counts as placed only when a person has said yes AND slam_toolbox has him there. It never moves R2.
"""
import math

from r2_nav.locate_core import MIN_MATCH, NOT_FOUND, join_scans

FRESH_S = 1.0             # s: an older /scan or /odom is none
STILL_S = 1.5             # s without moving before it looks
STILL_M, STILL_RAD = 0.03, math.radians(2)
TURN_STEP = math.radians(8)        # a scan is kept every so much turn
TURN_ALL = math.radians(345)       # this is a whole turn
TURN_MOST = math.radians(300)      # and from here it counts as one
TURN_IDLE_S = 20.0        # s without turning: it looks with what it has
NEAR_M, NEAR_RAD = 0.80, math.radians(30)      # round where a person put him
TAKEN_M, TAKEN_RAD = 0.35, math.radians(10)    # slam_toolbox has him there (it fits him to the walls its own way)
LOOSE_M, LOOSE_RAD = 0.60, math.radians(25)    # a mark that did not match the walls: it may move him more
AGAIN_S = 2.0             # s until it is asked again (once in many it left him turned 15 degrees)
TAKEN_S = 9.0             # s for slam_toolbox to do it
# The odometry drifts as he drives: a place found before he drove this much (m along, or turned in all) is no good
# any more (2027-01-01: found in the middle of a run, said yes to ten minutes later, 98 % and never taken)
OLD_M, OLD_RAD = 1.0, math.radians(180)
OLD_STILL_S = 6.0         # s standing before it looks again by itself: not at every short stop of a run


def compose(a, b):
    """Pose b (in a's child frame) in a's parent frame."""
    c, s = math.cos(a[2]), math.sin(a[2])
    return (a[0] + c * b[0] - s * b[1], a[1] + s * b[0] + c * b[1], math.remainder(a[2] + b[2], 2 * math.pi))


def frame_from(pose_map, pose_odom):
    """map -> odom, from the same R2 in both."""
    th = pose_map[2] - pose_odom[2]
    c, s = math.cos(th), math.sin(th)
    return (pose_map[0] - (c * pose_odom[0] - s * pose_odom[1]), pose_map[1] - (s * pose_odom[0] + c * pose_odom[1]),
            math.remainder(th, 2 * math.pi))


def apart(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1]), abs(math.remainder(a[2] - b[2], 2 * math.pi))


def finite_pose(v):
    return (isinstance(v, (list, tuple)) and len(v) == 3
            and all(isinstance(q, (int, float)) and not isinstance(q, bool) and math.isfinite(q) for q in v))


class LocateTask:
    def __init__(self):
        self.state, self.why = "waiting", "the map"
        self.percent = None
        self.offer = None         # {"id", "hand", "fitted", "map_odom"}
        self.offers = 0
        self.placed = False
        self.want = ("find", None)     # what to look for once it can; a map just chosen: it looks by itself
        self.job = 0              # the search out now: results of older ones are not used
        self.job_odom = None
        self.odom = self.odom_t = None
        self.rest = self.rest_t = None      # where it has stood since when
        self.gone = [0.0, 0.0]              # m and rad driven since the lidar scan of the search
        self.still_s = STILL_S
        self.scan = self.scan_t = None
        self.lidar = (0.0, 0.0)
        self.scans, self.poses, self.turned, self.turn_t = [], [], 0.0, 0.0
        self.last_th = None
        self.sent = self.asked = None       # when slam_toolbox was first and last asked

    # ---------- what comes in ----------
    def on_odom(self, now, pose):
        if not finite_pose(tuple(pose)):
            return
        self.odom, self.odom_t = tuple(pose), now
        if self.rest is None or apart(self.rest, pose)[0] > STILL_M or apart(self.rest, pose)[1] > STILL_RAD:
            if self.rest is not None:
                d, a = apart(self.rest, pose)
                self.gone[0] += d
                self.gone[1] += a
            self.rest, self.rest_t = tuple(pose), now

    def on_scan(self, now, points, pose, lidar):
        """points in base_link, seen from `pose` (odom)."""
        self.scan, self.scan_t, self.lidar = points, now, lidar
        if self.state != "turning" or pose is None:
            return
        if self.last_th is not None:
            step = math.remainder(pose[2] - self.last_th, 2 * math.pi)
            if abs(step) < TURN_STEP:
                return
            self.turned += step
        self.last_th, self.turn_t = pose[2], now
        self.scans.append(points)
        self.poses.append(tuple(pose))

    def on_command(self, now, cmd):
        """True when the order is one of ours and makes sense now."""
        op = cmd.get("op") if isinstance(cmd, dict) else None
        if op == "find":
            self._ask(("turned", None) if self.state == "turning" and len(self.scans) > 1 else ("find", None))
        elif op == "turn":
            self._ask(None)
            self.state, self.why = "turning", ""
            self.scans, self.poses, self.turned, self.turn_t, self.last_th = [], [], 0.0, now, None
        elif op == "place" and finite_pose(cmd.get("pose")):
            self._ask(("place", tuple(float(v) for v in cmd["pose"])))
        elif op == "yes" and self.state == "offer" and cmd.get("id") == self.offer["id"]:
            self.state, self.why, self.sent, self.placed = "confirming", "", None, False
        elif op == "no" and self.state in ("offer", "turning"):
            self._none(f"{NOT_FOUND}: " + ("not there" if self.state == "offer" else "the turn was left halfway"))
        else:
            return False
        return True

    def _ask(self, want):
        self.want, self.offer, self.percent, self.still_s = want, None, None, STILL_S
        self.job += 1             # whatever was being looked for no longer counts
        if want is not None:
            self.state, self.why = "waiting", ""

    def _none(self, why, percent=None):
        self.state, self.why, self.percent, self.offer = "not found", why, percent, None

    def _offer(self, pose, hand, fitted, percent):
        self.offers += 1
        self.offer = {"id": self.offers, "hand": hand, "fitted": fitted, "map_odom": frame_from(pose, self.job_odom)}
        self.state, self.why, self.percent = "offer", "", percent

    # ---------- the search, done elsewhere ----------
    def on_result(self, job, result):
        """locate_core's Result, for "find" and "turned"."""
        if job != self.job or self.state != "searching":
            return
        if result.found:
            p = result.place
            self._offer((p.x, p.y, p.th), False, True, result.percent)
        else:
            self._none(result.why, result.percent)

    def on_fit(self, job, place, asked):
        """The best place near where a person put him (None: none). If it does not match, his stays."""
        if job != self.job or self.state != "searching":
            return
        good = place is not None and place.match >= MIN_MATCH
        self._offer((place.x, place.y, place.th) if good else asked, True, good, None)

    def on_error(self, job, text):
        if job == self.job and self.state == "searching":
            self._none(f"{NOT_FOUND}: the search failed ({text})")

    # ---------- the clock ----------
    def _missing(self, now, ready):
        if not ready:
            return "the map"
        if self.odom_t is None or now - self.odom_t > FRESH_S:
            return "R2's odometry"
        if self.scan_t is None or now - self.scan_t > FRESH_S:
            return "the lidar"
        if now - self.rest_t < self.still_s:
            return "R2 to stand still"
        return ""

    def step(self, now, ready, map_odom=None):
        """ready: the map is loaded. map_odom: slam_toolbox's, now.
        -> None, ("search", job, kind, points, lidar, asked) or ("initialpose", (x, y, th) in map)."""
        if self.state == "turning":
            if abs(self.turned) >= TURN_ALL or (now - self.turn_t > TURN_IDLE_S and len(self.scans) > 1):
                self._ask(("turned", None))
            elif now - self.turn_t > TURN_IDLE_S:
                self._none(f"{NOT_FOUND}: he did not turn")
        if self.state == "offer" and (self.gone[0] > OLD_M or self.gone[1] > OLD_RAD):
            here = compose(self.offer["map_odom"], self.odom)
            self._ask(("place", here) if self.offer["hand"] else ("find", None))
            self.still_s = OLD_STILL_S
        if self.state == "waiting" and self.want is not None:
            self.why = self._missing(now, ready)
            if self.why:
                return None
            kind, asked = self.want
            points, lidar, whole = self.scan, self.lidar, False
            self.job_odom = self.odom
            if kind == "turned":
                points, lidar = join_scans(self.scans, self.poses, self.lidar)
                self.job_odom = self.poses[-1]           # the joined points are in the frame of the last scan
                whole = abs(self.turned) >= TURN_MOST
            self.want, self.state, self.gone = None, "searching", [0.0, 0.0]
            return ("search", self.job, "place" if kind == "place" else "find", points, lidar, asked if kind == "place" else whole)
        if self.state == "confirming":
            if self.odom_t is None or now - self.odom_t > FRESH_S:
                self.why = "waiting for R2's odometry"
                return None
            want = compose(self.offer["map_odom"], self.odom)
            if self.sent is None:
                self.sent = self.asked = now
                self.why = ""
                return ("initialpose", want)
            if map_odom is not None:
                d, a = apart(compose(map_odom, self.odom), want)
                loose = self.offer["hand"] and not self.offer["fitted"]
                if d <= (LOOSE_M if loose else TAKEN_M) and a <= (LOOSE_RAD if loose else TAKEN_RAD):
                    self.state, self.why, self.placed, self.offer = "placed", "", True, None
                    return None
            if now - self.sent > TAKEN_S:
                self.state, self.why = "offer", "R2 could not be placed there. Leave him still and press Find R2 again"
            elif now - self.asked > AGAIN_S:
                self.asked = now
                return ("initialpose", want)
        return None

    def report(self):
        """For the console (/locate/state). tf: map -> odom of the place on offer, to draw the map round R2."""
        o = self.offer
        return {"state": self.state, "why": self.why, "percent": self.percent, "placed": self.placed,
                "turned": round(abs(math.degrees(self.turned))) if self.state == "turning" else None,
                "id": o and o["id"], "hand": bool(o and o["hand"]), "fitted": bool(o and o["fitted"]),
                "tf": o and [round(v, 4) for v in o["map_odom"]]}
