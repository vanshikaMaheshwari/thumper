"""D* Lite: A* for maps that change (Koenig & Likhachev, 2002).

A* answers "cheapest route from here" from scratch every time. D* Lite searches
BACKWARDS from the goal and keeps that search between calls. When the risk on some
tiles changes, or the convoy moves on, it repairs only the part of the search those
changes touch, instead of starting again.

Same grid and step cost as `astar.py`: 8-connected, no cutting corners past impassable
tiles, and moving onto tile v costs  distance + tile_cost[v]  (tile_cost >= 0).

    ds = DStarLite(passable, start, goal, tile_cost)
    ds.compute(); ds.path()                      # first plan: a full backwards search
    ds.update(new_start, new_tile_cost); ds.compute(); ds.path()   # cheap repair

`expanded` counts tiles the search processed, so its work can be compared with A*'s.
"""

from __future__ import annotations

import heapq
import math
from itertools import count

import numpy as np

from .astar import NEIGHBOURS, Pos

INF = math.inf
_OCT = 2 - math.sqrt(2)  # octile distance: dx + dy - (2 - sqrt2) * min(dx, dy)


def grid_neighbours(passable: np.ndarray) -> list[list[tuple[int, float]]]:
    """For each passable tile (flat index y * w + x): the passable tiles one step away, with
    the step distance. Connectivity is symmetric, so this is both successors and predecessors."""
    h, w = passable.shape
    ok = passable.astype(bool).ravel().tolist()
    out: list[list[tuple[int, float]]] = [[] for _ in range(w * h)]
    for i in range(w * h):
        if not ok[i]:
            continue
        x, y = i % w, i // w
        for dx, dy, dist in NEIGHBOURS:
            nx, ny = x + dx, y + dy
            if not (0 <= nx < w and 0 <= ny < h) or not ok[ny * w + nx]:
                continue
            if dx and dy and not (ok[y * w + nx] and ok[ny * w + x]):
                continue  # no cutting corners past a mountain
            out[i].append((ny * w + nx, dist))
    return out


class DStarLite:
    def __init__(
        self, passable: np.ndarray, start: Pos, goal: Pos, tile_cost: np.ndarray,
        neighbours: list[list[tuple[int, float]]] | None = None,
    ):
        """`neighbours`: pass `grid_neighbours(passable)` to share it between searches on one map."""
        h, w = passable.shape
        self.w, self.h = w, h
        self.ok_arr = passable.astype(bool).ravel()
        self.ok = self.ok_arr.tolist()
        for x, y in (start, goal):
            if not (0 <= x < w and 0 <= y < h):
                raise ValueError(f"{(x, y)} is off the map")
        self.start, self.goal = self._id(start), self._id(goal)
        self.cost_arr = self._check(tile_cost)  # flat numpy copy, for fast diffs in update()
        self.cost = self.cost_arr.tolist()  # flat list, for fast reads in the search
        self.nbrs = neighbours if neighbours is not None else grid_neighbours(passable)
        n = w * h
        self.g = [INF] * n
        self.rhs = [INF] * n
        self.km = 0.0
        self.last = self.start
        self.heap: list = []
        self.open: dict[int, tuple[float, float]] = {}  # node -> its current key (heap entries are lazy)
        self.tie = count()
        self.expanded = 0
        if self.ok[self.goal]:
            self.rhs[self.goal] = 0.0
            self._push(self.goal)

    # ---------- grid helpers ----------
    def _id(self, p: Pos) -> int:
        return p[1] * self.w + p[0]

    def _pos(self, i: int) -> Pos:
        return (i % self.w, i // self.w)

    def _check(self, tile_cost: np.ndarray) -> np.ndarray:
        arr = np.asarray(tile_cost, dtype=float)
        if arr.shape != (self.h, self.w):
            raise ValueError("tile_cost must match the map")
        if (arr < 0).any():
            raise ValueError("tile costs must be non-negative")
        return arr.ravel().copy()

    def _h(self, a: int, b: int) -> float:
        w = self.w
        dx, dy = abs(a % w - b % w), abs(a // w - b // w)
        return dx + dy - _OCT * (dx if dx < dy else dy)

    # ---------- the D* Lite core ----------
    def _key(self, s: int) -> tuple[float, float]:
        m = min(self.g[s], self.rhs[s])
        return (m + self._h(self.start, s) + self.km, m)

    def _push(self, s: int) -> None:
        k = self._key(s)
        self.open[s] = k
        heapq.heappush(self.heap, (k, next(self.tie), s))

    def _top(self) -> tuple[tuple[float, float], int] | None:
        while self.heap:
            k, _, s = self.heap[0]
            if self.open.get(s) == k:
                return k, s
            heapq.heappop(self.heap)  # stale entry
        return None

    def _best_rhs(self, s: int) -> float:
        cost, g = self.cost, self.g
        return min((dist + cost[t] + g[t] for t, dist in self.nbrs[s]), default=INF)

    def _update_vertex(self, s: int) -> None:
        if s != self.goal:
            self.rhs[s] = self._best_rhs(s)
        if self.g[s] != self.rhs[s]:
            self._push(s)
        else:
            self.open.pop(s, None)

    def compute(self) -> None:
        """Bring g up to date for every tile the route from `start` can depend on."""
        g, rhs = self.g, self.rhs
        while True:
            top = self._top()
            if top is None:
                break
            k_old, u = top
            # `!=` rather than the optimised paper's `>`: float rounding can make two equal
            # keys differ in the last digit, and the search must not stop before start settles.
            if not (k_old < self._key(self.start) or rhs[self.start] != g[self.start]):
                break
            k_new = self._key(u)
            if k_old < k_new:
                self._push(u)  # its key went up (the start moved): requeue, don't expand yet
                continue
            del self.open[u]
            self.expanded += 1
            if g[u] > rhs[u]:  # locally overconsistent: settle it
                g[u] = rhs[u]
                # u just got cheaper, so it can only lower its neighbours' rhs: no full rescan.
                via = self.cost[u] + g[u]
                for p, dist in self.nbrs[u]:
                    if p != self.goal and dist + via < rhs[p]:
                        rhs[p] = dist + via
                        self._push(p)
            else:  # underconsistent: its route got dearer, so re-derive it and its neighbours
                g[u] = INF
                self._update_vertex(u)
                for p, _ in self.nbrs[u]:
                    self._update_vertex(p)

    def update(self, start: Pos, tile_cost: np.ndarray, eps: float = 0.0) -> int:
        """The convoy is now at `start` and tile costs are `tile_cost`.

        Tiles whose cost moved by no more than `eps` keep their old cost (sensor noise is
        not worth a repair). Returns how many tiles changed. Call compute() next.
        """
        new = self._check(tile_cost)
        s = self._id(start)
        if s != self.start:
            self.km += self._h(self.last, s)
            self.last = self.start = s
        changed = np.flatnonzero((np.abs(new - self.cost_arr) > eps) & self.ok_arr).tolist()
        for v in changed:
            self.cost[v] = self.cost_arr[v] = float(new[v])
        # Entering v got dearer or cheaper: every tile that steps onto v must re-derive its rhs.
        touched = {p for v in changed for p, _ in self.nbrs[v]}
        for p in touched:
            self._update_vertex(p)
        return len(changed)

    def path(self, max_steps: int | None = None) -> list[Pos] | None:
        """Cheapest route from start to goal (both included), or None if unreachable."""
        if not self.ok[self.start] or self.g[self.start] == INF and self.start != self.goal:
            return None
        cost, g = self.cost, self.g
        s, out = self.start, [self.start]
        limit = max_steps or self.w * self.h
        while s != self.goal:
            if len(out) > limit:
                return None  # should not happen once compute() has run
            s = min(self.nbrs[s], key=lambda t: t[1] + cost[t[0]] + g[t[0]])[0]
            out.append(s)
        return [self._pos(i) for i in out]
