"""Risk-aware A* on an 8-connected grid.

step cost = distance + lam * risk[tile] + mu * own_vibration[tile]

The extra terms are never negative, so the octile-distance heuristic stays admissible
and A* still returns the cheapest route.
"""

from __future__ import annotations

import heapq
import math
from itertools import count

import numpy as np

Pos = tuple[int, int]
SQRT2 = math.sqrt(2)
NEIGHBOURS = [
    (1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
    (1, 1, SQRT2), (1, -1, SQRT2), (-1, 1, SQRT2), (-1, -1, SQRT2),
]


def octile(a: Pos, b: Pos) -> float:
    dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
    return (dx + dy) + (SQRT2 - 2) * min(dx, dy)


def _extra_cost(shape: tuple[int, int], risk, own_vibration, lam: float, mu: float) -> np.ndarray:
    extra = np.zeros(shape)
    if risk is not None and lam:
        extra += lam * np.asarray(risk, dtype=float)
    if own_vibration is not None and mu:
        extra += mu * np.asarray(own_vibration, dtype=float)
    if (extra < 0).any():
        raise ValueError("risk and vibration costs must be non-negative")
    return extra


def arrival_weights(n: int, ticks_per_step: float, tau: float) -> list[float]:
    """How much to trust the CURRENT risk at a tile reached after k steps: 1 now, fading to 0."""
    return [math.exp(-k * ticks_per_step / tau) for k in range(n)]


def astar(
    start: Pos,
    goal: Pos,
    passable: np.ndarray,
    risk: np.ndarray | None = None,
    own_vibration: np.ndarray | None = None,
    lam: float = 0.0,
    mu: float = 0.0,
    usual_risk: np.ndarray | None = None,
    weights: list[float] | None = None,
    stats: dict | None = None,
) -> list[Pos] | None:
    """Cheapest path from start to goal (both included), or None if unreachable.

    With `usual_risk` and `weights`, a tile reached after k steps is priced with
    weights[k] x risk-now + (1 - weights[k]) x usual-risk: the risk expected on ARRIVAL.
    If `stats` is given, stats["expanded"] counts the tiles searched (to compare with D* Lite).
    """
    h, w = passable.shape
    for x, y in (start, goal):
        if not (0 <= x < w and 0 <= y < h) or not passable[y, x]:
            return None
    if start == goal:
        return [start]

    timed = usual_risk is not None and weights is not None and risk is not None and lam
    if timed:
        # base = distance-free part paid whatever the timing; delta = how far risk-now is above usual
        extra = _extra_cost((h, w), usual_risk, own_vibration, lam, mu).tolist()
        delta = (lam * (np.asarray(risk, dtype=float) - np.asarray(usual_risk, dtype=float))).tolist()
        last_w = len(weights) - 1
    else:
        extra = _extra_cost((h, w), risk, own_vibration, lam, mu).tolist()
    ok = passable.tolist()
    g: dict[Pos, float] = {start: 0.0}
    steps: dict[Pos, int] = {start: 0}
    came: dict[Pos, Pos] = {}
    closed: set[Pos] = set()
    tie = count()
    heap = [(octile(start, goal), next(tie), start)]

    while heap:
        _, _, cur = heapq.heappop(heap)
        if cur == goal:
            path = [cur]
            while cur in came:
                cur = came[cur]
                path.append(cur)
            return path[::-1]
        if cur in closed:
            continue
        closed.add(cur)
        if stats is not None:
            stats["expanded"] = stats.get("expanded", 0) + 1
        cx, cy = cur
        for dx, dy, dist in NEIGHBOURS:
            nx, ny = cx + dx, cy + dy
            if not (0 <= nx < w and 0 <= ny < h) or not ok[ny][nx]:
                continue
            if dx and dy and not (ok[cy][nx] and ok[ny][cx]):
                continue  # no cutting corners past a mountain
            ng = g[cur] + dist + extra[ny][nx]
            if timed:
                k = steps[cur] + 1
                ng += weights[min(k, last_w)] * delta[ny][nx]
                ng = max(ng, g[cur] + dist)  # never cheaper than the bare distance
            nxt = (nx, ny)
            if ng < g.get(nxt, math.inf):
                g[nxt] = ng
                steps[nxt] = steps[cur] + 1
                came[nxt] = cur
                heapq.heappush(heap, (ng + octile(nxt, goal), next(tie), nxt))
    return None


def path_cost(
    path: list[Pos], risk=None, own_vibration=None, lam: float = 0.0, mu: float = 0.0,
    usual_risk=None, weights: list[float] | None = None,
) -> float:
    """Cost of following `path` under the same cost function A* uses."""
    if not path:
        return math.inf
    total = 0.0
    for k, ((ax, ay), (bx, by)) in enumerate(zip(path, path[1:]), start=1):
        total += SQRT2 if ax != bx and ay != by else 1.0
        if risk is not None and usual_risk is not None and weights is not None:
            wk = weights[min(k, len(weights) - 1)]
            total += lam * max(0.0, wk * float(risk[by][bx]) + (1 - wk) * float(usual_risk[by][bx]))
        elif risk is not None:
            total += lam * float(risk[by][bx])
        if own_vibration is not None:
            total += mu * float(own_vibration[by][bx])
    return total




def cheapest_trees(
    sources: list[Pos],
    passable: np.ndarray,
    risk: np.ndarray | None = None,
    own_vibration: np.ndarray | None = None,
    lam: float = 0.0,
    mu: float = 0.0,
) -> np.ndarray:
    """Cheapest routes from each source to EVERY tile, in one call (SciPy's compiled Dijkstra,
    same step cost as A*). Returns a predecessor array, one row per source; `tree_path` reads
    one route out of a row.

    Used to price every convoy-to-field pairing at once: one search per field instead of one
    A* per pair, in a few milliseconds. Step costs depend only on the tile entered, so a route
    read out of a tree and reversed costs (to within its end tiles) what A* would plan.
    """
    from scipy.sparse import csr_matrix
    from scipy.sparse.csgraph import dijkstra

    h, w = passable.shape
    extra = _extra_cost((h, w), risk, own_vibration, lam, mu)
    ok = passable.astype(bool)
    ids = np.arange(h * w).reshape(h, w)
    rows, cols, weights = [], [], []
    for dx, dy, dist in NEIGHBOURS:
        # tiles (x, y) whose neighbour (x+dx, y+dy) is on the map
        ys = slice(max(0, -dy), h - max(0, dy))
        xs = slice(max(0, -dx), w - max(0, dx))
        ys2 = slice(max(0, dy), h - max(0, -dy))
        xs2 = slice(max(0, dx), w - max(0, -dx))
        valid = ok[ys, xs] & ok[ys2, xs2]
        if dx and dy:  # no cutting corners past a mountain
            valid &= ok[ys, xs2] & ok[ys2, xs]
        rows.append(ids[ys, xs][valid])
        cols.append(ids[ys2, xs2][valid])
        weights.append(dist + extra[ys2, xs2][valid])
    graph = csr_matrix((np.concatenate(weights), (np.concatenate(rows), np.concatenate(cols))), shape=(h * w, h * w))
    starts = [y * w + x for x, y in sources]
    _, pred = dijkstra(graph, directed=True, indices=starts, return_predecessors=True)
    for k, (x, y) in enumerate(sources):
        if not ok[y, x]:
            pred[k, :] = -9999  # a blocked source reaches nothing
    return np.atleast_2d(pred)


def tree_path(pred: np.ndarray, source: Pos, target: Pos, width: int) -> list[Pos] | None:
    """Route from a tree's source to `target` (both included), or None if unreachable."""
    s, t = source[1] * width + source[0], target[1] * width + target[0]
    if t == s:
        return [source]
    if pred[t] < 0:
        return None
    path = [t]
    while path[-1] != s:
        path.append(int(pred[path[-1]]))
    return [(i % width, i // width) for i in reversed(path)]
