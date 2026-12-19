# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""The lidar's Adjust button (Setup -> Sensors): where it points and what R2's own body hides, worked
out from where it sees R2 (pure: no ROS; scan_crop serves it as /lidar/auto_align).

With nothing within 50 cm of R2, the only things the lidar sees up close are R2's own legs and
body: the longest arc of rays nearer than 35 cm. R2 is symmetric, so the middle of that arc is
straight behind the lidar's place on R2: R2's ahead is the opposite way. The blind sector is that arc
with 5 deg spare each side. Angles are /scan_raw's as they arrive (the driver mirrors the scan when
the lidar is upside down), so yaw_deg = -(centre + 180) holds either way; the blind sector goes back
to the lidar's own degrees (sensors.yaml), un-mirrored when it is upside down, as config.scan_sectors
mirrors it again. Upside down itself cannot be told from this (R2 is symmetric): the card's value
stays. Nothing is written: the console shows the proposal and the user saves it.
"""

import json
import math

MIN_SCANS = 20            # two seconds at 10 turns a second
DROID_M = 0.35            # nearer than this, in at least half the scans: R2 itself
CLEAR_M = 0.50            # between DROID_M and this, outside R2's arc: something in the way
GAP_DEG = 3               # holes this wide in R2's arc are still R2
MIN_ARC_DEG, MAX_ARC_DEG = 60, 300
MARGIN_DEG = 5


def _wrap(a):
    return (a + 180.0) % 360.0 - 180.0


def _deg_index(rad):
    """The whole degree -180..179 a ray falls in, as 0..359."""
    return (int(math.floor(math.degrees(rad) + 0.5)) + 180) % 360 if math.isfinite(rad) else None


def _counts(scans, lo, hi):
    """For each whole degree (index 0..359 = -180..179), in how many scans a ray read lo <= r < hi."""
    out = [0] * 360
    for angle_min, inc, ranges in scans:
        seen = set()
        for i, r in enumerate(ranges):
            if r is None or not math.isfinite(r) or not lo <= r < hi:
                continue
            d = _deg_index(angle_min + i * inc)
            if d is not None:
                seen.add(d)
        for d in seen:
            out[d] += 1
    return out


def _arc(droid):
    """The longest circular run of True (gaps up to GAP_DEG joined): (first, last) indexes, or None."""
    if not any(droid):
        return None
    filled = list(droid)
    if not all(droid):
        start = droid.index(False)
        i = 0
        while i < 360:                        # walk the circle from a False, filling short gaps
            j = (start + i) % 360
            if not droid[j]:
                n = 0
                while n < 360 and not droid[(j + n) % 360]:
                    n += 1
                if n <= GAP_DEG:
                    for k in range(n):
                        filled[(j + k) % 360] = True
                i += n
            else:
                i += 1
    if all(filled):
        return 0, 359
    best, start = None, filled.index(False)
    i = 0
    while i < 360:
        j = (start + i) % 360
        if filled[j]:
            n = 0
            while n < 360 and filled[(j + n) % 360]:
                n += 1
            if best is None or n > best[1]:
                best = (j, n)
            i += n
        else:
            i += 1
    first, n = best
    return first, (first + n - 1) % 360


def _side(base_deg):
    if abs(base_deg) < 1:
        return "straight ahead"
    if abs(base_deg) > 179:
        return "straight behind"
    return f"{abs(base_deg):.0f} deg {'left' if base_deg > 0 else 'right'}"


def propose(scans, inverted):
    """The Adjust proposal from recent /scan_raw scans: each (angle_min, angle_increment, ranges).
    {"ok": True, "yaw_deg", "fov_deg": 360, "blind_sectors": [[a, b]], "arc": [lo, hi], "scans"} or
    {"ok": False, "why", "scans"}."""
    n = len(scans)
    if n < MIN_SCANS:
        return {"ok": False, "scans": n, "why": "the lidar is not spinning (too few scans): start it and try again"}
    half = (n + 1) // 2
    droid = [c >= half for c in _counts(scans, 0.0, DROID_M)]
    arc = _arc(droid)
    if arc is None:
        return {"ok": False, "scans": n, "why": "the lidar does not see R2 within 35 cm: is it mounted on R2?"}
    lo, hi = arc[0] - 180, arc[1] - 180
    width = (hi - lo) % 360
    if width < MIN_ARC_DEG or width > MAX_ARC_DEG:
        return {"ok": False, "scans": n, "arc": [lo, hi],
                "why": f"R2's body fills {width} deg of the lidar's view: expected {MIN_ARC_DEG} to {MAX_ARC_DEG}"}
    centre = lo + width / 2.0
    yaw = int(round(_wrap(-(centre + 180.0))))
    if yaw == -180:
        yaw = 180
    # something in the way: 35-50 cm in at least half the scans, outside R2's arc and its margin
    near = _counts(scans, DROID_M, CLEAR_M)
    for idx in range(360):
        d = idx - 180
        if near[idx] >= half and (d - (lo - MARGIN_DEG)) % 360 > width + 2 * MARGIN_DEG:
            rs = sorted(r for a, inc, ranges in scans for i, r in enumerate(ranges)
                        if r is not None and math.isfinite(r) and DROID_M <= r < CLEAR_M
                        and _deg_index(a + i * inc) == idx)
            cm = rs[len(rs) // 2] * 100
            return {"ok": False, "scans": n, "arc": [lo, hi],
                    "why": f"something at {cm:.0f} cm, {_side(_wrap(yaw + d))} of R2: clear 50 cm round R2 and try again"}
    a, b = int(_wrap(lo - MARGIN_DEG)), int(_wrap(hi + MARGIN_DEG))
    blind = [-b, -a] if inverted else [a, b]
    return {"ok": True, "yaw_deg": yaw, "fov_deg": 360, "blind_sectors": [blind], "arc": [lo, hi], "scans": n}


def answer(buffer, lidar):
    """The /lidar/auto_align reply (success, JSON message) for the scans buffered and the lidar's
    sensors.yaml entry (None: there is no lidar)."""
    if lidar is None:
        return False, json.dumps({"ok": False, "scans": len(buffer), "why": "no lidar in sensors.yaml"})
    p = propose(list(buffer), bool(lidar.get("inverted", False)))
    return p["ok"], json.dumps(p)
