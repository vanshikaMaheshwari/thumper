"""Route planning and replanning for convoys.

Today: re-run A* from the convoy's current tile when risk changes and switch only if the
new route is clearly cheaper (hysteresis, so convoys don't flicker between routes).
Later: swap in D* Lite (incremental repair) behind the same `Planner` interface.
"""

from __future__ import annotations

import numpy as np

from .. import config
from ..sim.terrain import Terrain
from .astar import Pos, astar, path_cost


class Planner:
    def __init__(self, terrain: Terrain, lam: float = config.LAMBDA, mu: float = config.MU):
        self.terrain = terrain
        self.lam = lam
        self.mu = mu
        # A convoy's own vibration is worse on deep sand, which carries it further.
        self.own_vibration = terrain.sand_depth.copy()

    def plan(self, start: Pos, goal: Pos, risk: np.ndarray) -> list[Pos] | None:
        return astar(start, goal, self.terrain.passable, risk, self.own_vibration, self.lam, self.mu)

    def cost(self, path: list[Pos], risk: np.ndarray) -> float:
        return path_cost(path, risk, self.own_vibration, self.lam, self.mu)

    def replan(self, remaining: list[Pos], goal: Pos, risk: np.ndarray) -> list[Pos] | None:
        """Return a better route from remaining[0], or None to keep the current one."""
        if not remaining:
            return None
        candidate = self.plan(remaining[0], goal, risk)
        if candidate is None or candidate == remaining:
            return None
        if self.cost(candidate, risk) < self.cost(remaining, risk) * (1 - config.REPLAN_GAIN):
            return candidate
        return None
