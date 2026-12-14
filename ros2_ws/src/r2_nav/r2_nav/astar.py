"""A* on an occupancy grid: planning, snapping, simplification and a carrot.

Pure module (numpy only, no rclpy). Cells are (row, col); `blocked` is the
bool mask from grid_map.blocked_mask (True = the robot centre cannot be there).
"""
import heapq
import math

SQRT2 = math.sqrt(2.0)
_MOVES = [(-1, 0, 1.0), (1, 0, 1.0), (0, -1, 1.0), (0, 1, 1.0),
          (-1, -1, SQRT2), (-1, 1, SQRT2), (1, -1, SQRT2), (1, 1, SQRT2)]


def _free(blocked, cell):
    r, c = cell
    h, w = blocked.shape
    return 0 <= r < h and 0 <= c < w and not blocked[r, c]


def _octile(r, c, gr, gc):
    dr, dc = abs(r - gr), abs(c - gc)
    return (dr + dc) + (SQRT2 - 2.0) * min(dr, dc)


def astar(blocked, start, goal, max_expansions=200_000):
    """8-connected A* with an octile heuristic.

    A diagonal step needs both orthogonal neighbours free (no corner cutting).
    Returns the cell list start..goal, or None (blocked/out-of-range ends, no
    route, or more than max_expansions expansions).
    """
    start, goal = (int(start[0]), int(start[1])), (int(goal[0]), int(goal[1]))
    if not (_free(blocked, start) and _free(blocked, goal)):
        return None
    if start == goal:
        return [start]
    h, w = blocked.shape
    gr, gc = goal
    g_cost = {start: 0.0}
    parent = {}
    closed = set()
    heap = [(_octile(start[0], start[1], gr, gc), 0, start)]
    tie = 0
    expansions = 0
    while heap:
        _, _, cur = heapq.heappop(heap)
        if cur in closed:
            continue
        if cur == goal:
            path = [cur]
            while cur in parent:
                cur = parent[cur]
                path.append(cur)
            path.reverse()
            return path
        closed.add(cur)
        expansions += 1
        if expansions > max_expansions:
            return None
        r, c = cur
        g0 = g_cost[cur]
        for dr, dc, cost in _MOVES:
            nr, nc = r + dr, c + dc
            if not (0 <= nr < h and 0 <= nc < w) or blocked[nr, nc]:
                continue
            if dr and dc and (blocked[r + dr, c] or blocked[r, c + dc]):
                continue
            nxt = (nr, nc)
            if nxt in closed:
                continue
            ng = g0 + cost
            if ng < g_cost.get(nxt, math.inf):
                g_cost[nxt] = ng
                parent[nxt] = cur
                tie += 1
                heapq.heappush(heap, (ng + _octile(nr, nc, gr, gc), tie, nxt))
    return None


def nearest_free(blocked, cell, max_cells):
    """Nearest free cell within max_cells rings (Chebyshev) of `cell`, or None.

    Ring by ring, so the first ring with a free cell wins; inside it the
    Euclidean-closest cell is returned.
    """
    r0, c0 = int(cell[0]), int(cell[1])
    h, w = blocked.shape
    if not (0 <= r0 < h and 0 <= c0 < w):
        return None
    if not blocked[r0, c0]:
        return (r0, c0)
    for ring in range(1, int(max_cells) + 1):
        best, best_d = None, math.inf
        for r in range(max(0, r0 - ring), min(h, r0 + ring + 1)):
            for c in range(max(0, c0 - ring), min(w, c0 + ring + 1)):
                if max(abs(r - r0), abs(c - c0)) != ring or blocked[r, c]:
                    continue
                d = (r - r0) ** 2 + (c - c0) ** 2
                if d < best_d:
                    best, best_d = (r, c), d
        if best is not None:
            return best
    return None


def line_free(blocked, a, b):
    """True when every cell on the Bresenham line a..b (inclusive) is free.

    A diagonal step also needs both orthogonal neighbours free (the same
    corner rule as astar), so a line cannot slip between two blocked cells
    that touch at a corner.
    """
    r, c = int(a[0]), int(a[1])
    r1, c1 = int(b[0]), int(b[1])
    dr, dc = abs(r1 - r), abs(c1 - c)
    sr = 1 if r1 > r else -1
    sc = 1 if c1 > c else -1
    err = dc - dr
    while True:
        if not _free(blocked, (r, c)):
            return False
        if r == r1 and c == c1:
            return True
        e2 = 2 * err
        pr, pc = r, c
        if e2 > -dr:
            err -= dr
            c += sc
        if e2 < dc:
            err += dc
            r += sr
        if r != pr and c != pc and not (_free(blocked, (pr, c)) and _free(blocked, (r, pc))):
            return False


def simplify(cells, blocked):
    """Line-of-sight pruning: keep the farthest visible cell from each anchor."""
    if len(cells) <= 2:
        return list(cells)
    out = [cells[0]]
    i = 0
    n = len(cells)
    while i < n - 1:
        j = n - 1
        while j > i + 1 and not line_free(blocked, cells[i], cells[j]):
            j -= 1
        out.append(cells[j])
        i = j
    return out


def plan_path(grid, blocked, start_xy, goal_xy, start_snap_m=0.5, goal_snap_m=0.25):
    """World-frame, simplified path or None.

    Start and goal snap to the nearest free cell within their limit (metres).
    """
    s = grid.to_cell(*start_xy)
    g = grid.to_cell(*goal_xy)
    if s is None or g is None:
        return None
    s = nearest_free(blocked, s, int(math.ceil(start_snap_m / grid.resolution - 1e-9)))
    g = nearest_free(blocked, g, int(math.ceil(goal_snap_m / grid.resolution - 1e-9)))
    if s is None or g is None:
        return None
    cells = astar(blocked, s, g)
    if cells is None:
        return None
    return [grid.to_world(r, c) for r, c in simplify(cells, blocked)]


def path_length(points):
    return float(sum(math.hypot(b[0] - a[0], b[1] - a[1])
                     for a, b in zip(points, points[1:])))


def carrot(points, pose_xy, lookahead=0.8):
    """(target, metres left along the path, final).

    The pose is projected onto the polyline; the target is `lookahead` metres
    further along it, or the last point (final=True) when that runs past the end.
    """
    pts = [(float(x), float(y)) for x, y in points]
    px, py = float(pose_xy[0]), float(pose_xy[1])
    if len(pts) == 1:
        return pts[0], math.hypot(pts[0][0] - px, pts[0][1] - py), True
    best_d, best_i, best_t = math.inf, 0, 0.0
    for i in range(len(pts) - 1):
        (ax, ay), (bx, by) = pts[i], pts[i + 1]
        vx, vy = bx - ax, by - ay
        seg2 = vx * vx + vy * vy
        t = 0.0 if seg2 == 0 else min(1.0, max(0.0, ((px - ax) * vx + (py - ay) * vy) / seg2))
        d = math.hypot(ax + t * vx - px, ay + t * vy - py)
        if d < best_d:
            best_d, best_i, best_t = d, i, t
    (ax, ay), (bx, by) = pts[best_i], pts[best_i + 1]
    seg_len = math.hypot(bx - ax, by - ay)
    remaining = (1.0 - best_t) * seg_len + path_length(pts[best_i + 1:])
    if remaining <= lookahead:
        return pts[-1], remaining, True
    need = lookahead
    x, y = ax + best_t * (bx - ax), ay + best_t * (by - ay)
    i = best_i
    while True:
        if i + 1 >= len(pts):  # float drift: the sum fell short of lookahead
            return pts[-1], remaining, True
        bx, by = pts[i + 1]
        d = math.hypot(bx - x, by - y)
        if d >= need:
            if i + 1 == len(pts) - 1 and d - need <= 1e-9:  # lands on the end
                return pts[-1], remaining, True
            f = need / d if d else 0.0
            return (x + f * (bx - x), y + f * (by - y)), remaining, False
        need -= d
        x, y = bx, by
        i += 1
