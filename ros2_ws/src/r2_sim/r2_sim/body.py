# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
"""R2's real shape on the floor, for bumping into things: the front foot, the two outer feet and
the skirt, as convex polygons. Origin: the middle of the outer feet's axle, the point it turns
about (the front foot is a caster). Metres, x forward, y left."""

import math


def _axes(poly):
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        n = math.hypot(x1 - x0, y1 - y0)
        if n > 1e-9:
            yield (y1 - y0) / n, -(x1 - x0) / n


def polygons_touch(a, b):
    """Two convex polygons overlap: no side of either separates them."""
    for poly in (a, b):
        for nx, ny in _axes(poly):
            pa = [x * nx + y * ny for x, y in a]
            pb = [x * nx + y * ny for x, y in b]
            if max(pa) < min(pb) or max(pb) < min(pa):
                return False
    return True


def circle_touches(poly, cx, cy, r):
    inside, best = [], math.inf
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        ex, ey = x1 - x0, y1 - y0
        k = max(0.0, min(1.0, ((cx - x0) * ex + (cy - y0) * ey) / (ex * ex + ey * ey)))
        best = min(best, math.hypot(cx - x0 - k * ex, cy - y0 - k * ey))
        inside.append(ex * (cy - y0) - ey * (cx - x0) >= 0)
    return best < r or all(inside) or not any(inside)


class Body:
    def __init__(self, front_tip, front_width, front_back, side_front, side_back, width, gap,
                 skirt_front, skirt_back, skirt_width, skirt_z, caps=None):
        """front_tip, front_back: the front foot's tip and back edge; side_front, side_back: how far
        the outer feet reach ahead of and behind the axle; width, gap: across the outer feet, outside
        and inside; skirt_front, skirt_back: its edges (back is negative behind the axle);
        skirt_z: its lowest height, things lower than that go under it. caps: what sticks out high on the
        outer legs, {half_width, front, back, z}: from the centre, and their lowest height."""
        fw, out, inn = front_width / 2, width / 2, gap / 2
        self.feet = [[(front_back, -fw), (front_tip - 0.06, -fw), (front_tip, -0.72 * fw),
                      (front_tip, 0.72 * fw), (front_tip - 0.06, fw), (front_back, fw)]]
        c = 0.24 * (out - inn) / 2                       # the outer feet's cut front corners
        for a, b in ((inn, out), (-out, -inn)):
            self.feet.append([(-side_back, a), (side_front - 0.05, a), (side_front, a + c),
                              (side_front, b - c), (side_front - 0.05, b), (-side_back, b)])
        cx, rx, ry = (skirt_front + skirt_back) / 2, (skirt_front - skirt_back) / 2, skirt_width / 2
        self.skirt = [(cx + rx * math.cos(math.tau * i / 24), ry * math.sin(math.tau * i / 24)) for i in range(24)]
        self.skirt_z = skirt_z
        self.caps, self.caps_z = [], math.inf
        if caps:
            a, b, hw, self.caps_z = caps["back"], caps["front"], caps["half_width"], caps["z"]
            self.caps = [[(a, y0), (b, y0), (b, y1), (a, y1)] for y0, y1 in ((inn, hw), (-hw, -inn))]
        # m from the origin to its farthest corner: what it needs free all round to turn on the spot
        self.sweep = max(math.hypot(x, y) for p in self.feet + [self.skirt] + self.caps for x, y in p)

    def touches(self, world, pose):
        """True if R2 standing at pose would overlap a wall or an obstacle."""
        x, y, th = pose
        c, s = math.cos(th), math.sin(th)
        place = lambda poly: [(x + px * c - py * s, y + px * s + py * c) for px, py in poly]   # noqa: E731
        feet, skirt, caps = [place(p) for p in self.feet], place(self.skirt), [place(p) for p in self.caps]
        x0, x1, y0, y1 = world.room
        if not all(x0 <= px <= x1 and y0 <= py <= y1 for p in feet + [skirt] + caps for px, py in p):
            return True
        for o in world.obstacles:
            half = o["r"] if o["kind"] == "post" else math.hypot(o["w"], o["h"]) / 2
            if math.hypot(o["x"] - x, o["y"] - y) > half + self.sweep:
                continue
            parts = feet + ([skirt] if o["height"] > self.skirt_z else []) + (caps if o["height"] > self.caps_z else [])
            if o["kind"] == "post":
                if any(circle_touches(p, o["x"], o["y"], o["r"]) for p in parts):
                    return True
            else:
                w, h = o["w"] / 2, o["h"] / 2
                box = [(o["x"] - w, o["y"] - h), (o["x"] + w, o["y"] - h), (o["x"] + w, o["y"] + h), (o["x"] - w, o["y"] + h)]
                if any(polygons_touch(p, box) for p in parts):
                    return True
        return False
