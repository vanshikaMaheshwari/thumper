"""Route planning and replanning for convoys.

plan(): a fresh A* route (a new trip).
replan(): while a convoy is on the move, look for a better route from where it is now and
switch only if it is clearly cheaper (hysteresis, so convoys don't flicker between routes).

Replanning uses D* Lite by default (config.REPLANNER): each convoy keeps its own search,
and when risk changes or the convoy moves on, D* Lite repairs only the part of that search
the change touches instead of starting again (pathing/dstar_lite.py).

Tiles are priced with the risk expected when the convoy ARRIVES (config.ARRIVAL_PLANNING):
the forecast for near tiles, fading into the tile's usual risk for far ones. A* measures
"near" in steps along the route; D* Lite needs one fixed cost per tile, so it measures it
in straight-line (octile) distance from the convoy. Both then judge the result with the
same `cost()`, so the switch-or-keep decision is identical.
"""

from __future__ import annotations

import numpy as np

from .. import config
from ..sim.terrain import Terrain
from .astar import Pos, arrival_weights, astar, path_cost
from .dstar_lite import DStarLite, grid_neighbours


class Planner:
    def __init__(self, terrain: Terrain, lam: float = config.LAMBDA, mu: float = config.MU):
        self.terrain = terrain
        self.lam = lam
        self.mu = mu
        # A convoy's own vibration is worse on deep sand, which carries it further.
        self.own_vibration = terrain.sand_depth.copy()
        # Set by the world each tick when arrival-time planning is on: how risky each tile
        # usually is (a slow moving average of predictions). None = plan with risk now only.
        self.usual_risk: np.ndarray | None = None
        self.weights = arrival_weights(400, config.CONVOY_MOVE_EVERY, config.ARRIVAL_TAU_TICKS)
        self.replanner = config.REPLANNER
        self._searches: dict[object, DStarLite] = {}  # one live D* Lite search per convoy
        self._neighbours: list | None = None  # the grid's links, built once and shared
        h, w = terrain.passable.shape
        self._ys, self._xs = np.mgrid[0:h, 0:w]
        self.stats = {"replans": 0, "dstar_expanded": 0, "dstar_new_searches": 0}

    def plan(self, start: Pos, goal: Pos, risk: np.ndarray) -> list[Pos] | None:
        return astar(start, goal, self.terrain.passable, risk, self.own_vibration, self.lam, self.mu,
                     self.usual_risk, self.weights)

    def cost(self, path: list[Pos], risk: np.ndarray) -> float:
        return path_cost(path, risk, self.own_vibration, self.lam, self.mu, self.usual_risk, self.weights)

    def tile_cost(self, start: Pos, risk: np.ndarray) -> np.ndarray:
        """Extra cost of entering each tile, as seen from a convoy at `start` (D* Lite's input)."""
        expected = risk
        if self.usual_risk is not None:
            dx, dy = np.abs(self._xs - start[0]), np.abs(self._ys - start[1])
            steps = np.minimum(np.rint(dx + dy - (2 - np.sqrt(2)) * np.minimum(dx, dy)), len(self.weights) - 1)
            wk = np.asarray(self.weights)[steps.astype(int)]
            expected = wk * risk + (1 - wk) * self.usual_risk
        return self.lam * np.maximum(expected, 0.0) + self.mu * self.own_vibration

    def _dstar(self, key: object, start: Pos, goal: Pos, risk: np.ndarray) -> list[Pos] | None:
        costs = self.tile_cost(start, risk)
        search = self._searches.get(key)
        if search is None or search.goal != goal[1] * search.w + goal[0]:
            if self._neighbours is None:
                self._neighbours = grid_neighbours(self.terrain.passable)
            search = DStarLite(self.terrain.passable, start, goal, costs, self._neighbours)
            self._searches[key] = search
            self.stats["dstar_new_searches"] += 1
        else:
            search.update(start, costs, eps=config.DSTAR_EPS)
        before = search.expanded
        search.compute()
        self.stats["dstar_expanded"] += search.expanded - before
        return search.path()

    def replan(self, remaining: list[Pos], goal: Pos, risk: np.ndarray, key: object = None) -> list[Pos] | None:
        """Return a better route from remaining[0], or None to keep the current one.

        `key` names the convoy, so D* Lite can reuse its search. Without one, A* runs.
        """
        if not remaining:
            return None
        self.stats["replans"] += 1
        if key is not None and self.replanner == "dstar_lite":
            candidate = self._dstar(key, remaining[0], goal, risk)
        else:
            candidate = self.plan(remaining[0], goal, risk)
        if candidate is None or candidate == remaining:
            return None
        if self.cost(candidate, risk) < self.cost(remaining, risk) * (1 - config.REPLAN_GAIN):
            return candidate
        return None
