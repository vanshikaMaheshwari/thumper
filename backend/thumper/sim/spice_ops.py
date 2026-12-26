"""Spice dispatch: keeps every harvester on the field worth the most to the fleet.

Every ASSIGN_EVERY ticks (and right after a thumper drops) it re-prices every pairing of
convoy and field, using one cheapest-route tree per field (pathing/astar.py) and the
predicted worm risk along each route. optimise/spice.py turns those prices into a plan.

- A convoy that just delivered always takes its place in the newest plan.
- Convoys still heading out (not yet loaded) switch only if the whole fleet gains
  ASSIGN_GAIN or more, so they don't flip back and forth between fields.
- Convoys already harvesting or bringing spice home keep their field.

All the trees come from one call to SciPy's compiled Dijkstra, a few milliseconds, so
pricing runs inside the tick.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from .. import config
from ..optimise.spice import (
    UNREACHABLE,
    assign_fields,
    expected_rate,
    nearest_fields,
    plan_value,
)
from ..pathing.astar import cheapest_trees, tree_path
from ..predict.history import HORIZON
from .terrain import Site

if TYPE_CHECKING:
    from .world import Convoy, World

Trees = dict[str, np.ndarray]


def build_trees(world: World, risk: np.ndarray) -> Trees:
    """One cheapest-route tree out of every field (a few ms for all of them)."""
    p = world.planner
    fields = world.terrain.fields
    pred = cheapest_trees([f.pos for f in fields], world.terrain.passable, risk, p.own_vibration, p.lam, p.mu)
    return {f.name: pred[k] for k, f in enumerate(fields)}


class SpiceOps:
    def __init__(self, world: World):
        self.world = world
        self.fields: list[Site] = list(world.terrain.fields)
        self.trees: Trees = {}
        self.risk: np.ndarray = world.risk  # the risk snapshot the trees were built from
        self.priced_tick = -10**9
        self.dirty = True  # something changed sharply (a thumper): re-price soon
        self.mode = config.SPICE_ASSIGNMENT
        self._summary: dict = {}

    @property
    def convoys(self) -> list[Convoy]:
        return [c for c in self.world.convoys if c.kind == "spice"]

    # ---------- pricing ----------
    def due(self) -> bool:
        return self.dirty or self.world.tick - self.priced_tick >= config.ASSIGN_EVERY

    def install(self, trees: Trees, risk: np.ndarray, tick: int) -> None:
        self.trees, self.risk, self.priced_tick, self.dirty = trees, risk, tick, False
        self.reassign()
        self._summary = self._build_summary()

    def price(self, c: Convoy, field: Site, start: tuple[int, int] | None = None) -> dict | None:
        """Expected value of `c` working `field`, starting from `start` (default: where it is)."""
        tree = self.trees.get(field.name)
        if tree is None:
            return None
        width = self.world.terrain.width
        out = tree_path(tree, field.pos, start or c.pos, width)  # field -> start; reversed it's the way out
        back = tree_path(tree, field.pos, c.home.pos, width)
        if out is None or back is None:
            return None
        steps = len(out) - 1 + len(back) - 1
        trip = steps * config.CONVOY_MOVE_EVERY + config.HARVEST_TICKS
        on_route = sum(float(self.risk[y, x]) for x, y in out[1:] + back[1:])
        at_field = float(self.risk[field.y, field.x])
        exposure = config.ASSIGN_HAZARD * (
            on_route * config.CONVOY_MOVE_EVERY / HORIZON + at_field * config.HARVEST_TICKS / HORIZON
        )
        cargo = self.world.harvest_amount(field)
        return {
            "rate": expected_rate(cargo, trip, exposure, config.RESPAWN_TICKS),
            "distance": len(out) - 1,
            "trip": trip,
            "loss": 1 - float(np.exp(-exposure)),
            "cargo": cargo,
        }

    def _matrices(self, convoys: list[Convoy], from_home: bool = False):
        values = np.full((len(convoys), len(self.fields)), UNREACHABLE)
        distances = np.full_like(values, np.inf)
        for i, c in enumerate(convoys):
            for j, f in enumerate(self.fields):
                p = self.price(c, f, c.home.pos if from_home else None)
                if p:
                    values[i, j], distances[i, j] = p["rate"], p["distance"]
        return values, distances

    def _plan(self, values, distances, capacity: list[int], taken: list[int]) -> list[int]:
        if self.mode == "nearest":
            return nearest_fields(distances)
        return assign_fields(values, capacity, config.FIELD_CROWDING, taken)

    # ---------- dispatch ----------
    def reassign(self, just_delivered: Convoy | None = None) -> None:
        """Re-plan the convoys that haven't loaded yet (plus one that just delivered)."""
        if not self.trees:
            return
        free = [
            c for c in self.convoys
            if c is just_delivered or (c.status == "moving" and c.heading == "outbound")
        ]
        if not free:
            return
        index = {f.name: j for j, f in enumerate(self.fields)}
        taken = [0] * len(self.fields)
        for c in self.convoys:
            if c not in free and c.status != "lost" and c.target.name in index:
                taken[index[c.target.name]] += 1  # harvesting there, or bringing its spice home
        capacity = [config.FIELD_CAPACITY - t for t in taken]

        values, distances = self._matrices(free)
        plan = self._plan(values, distances, capacity, taken)
        current = [index.get(c.target.name, -1) for c in free]
        if just_delivered is None and self.mode == "optimise":  # already on the way: switch only for a clear gain
            crowded = any(current.count(j) > capacity[j] for j in set(current) if j >= 0)
            new = plan_value(values, plan, config.FIELD_CROWDING, taken)
            old = plan_value(values, current, config.FIELD_CROWDING, taken)
            if not crowded and new <= old * (1 + config.ASSIGN_GAIN):
                return
        for c, j in zip(free, plan):
            if j < 0:
                continue
            field = self.fields[j]
            changed = field.name != c.target.name
            c.target = field
            if c is just_delivered:
                self.world._head_to(c, "outbound")
            elif changed:
                self.world._head_to(c, "outbound")
                if self.world.tick == 0:
                    continue  # the opening plan isn't news
                self.world.emit(
                    "assign",
                    f"{c.name} switched to {field.name}: more spice per trip for the risk",
                    convoy=c.id,
                )

    def dispatch(self, c: Convoy) -> None:
        """A convoy is at home with an empty hold: send it to its field in the newest plan."""
        if self.trees:
            self.reassign(just_delivered=c)
        else:
            self.world._head_to(c, "outbound")

    def step(self) -> None:
        if self.due():
            self.install(build_trees(self.world, self.world.risk), self.world.risk, self.world.tick)

    # ---------- reporting ----------
    def _build_summary(self) -> dict:
        """Steady-state comparison: each convoy's trips start and end at home."""
        convoys = self.convoys
        values, distances = self._matrices(convoys, from_home=True)
        full = [config.FIELD_CAPACITY] * len(self.fields)
        best = assign_fields(values, full, config.FIELD_CROWDING)
        naive = nearest_fields(distances)
        per_day = config.DAY_TICKS
        fields = []
        for j, f in enumerate(self.fields):
            fields.append({
                "name": f.name,
                "x": f.x,
                "y": f.y,
                "yield": round(self.world.harvest_amount(f), 1),
                "risk": round(float(self.risk[f.y, f.x]), 3),
            })
        return {
            "mode": self.mode,
            "fields": fields,
            "optimisedPerDay": round(plan_value(values, best, config.FIELD_CROWDING) * per_day, 1),
            "nearestPerDay": round(plan_value(values, naive, config.FIELD_CROWDING) * per_day, 1),
            "pricedTick": self.priced_tick,
        }

    def summary(self) -> dict:
        index = {f.name: j for j, f in enumerate(self.fields)}
        rows = []
        for c in self.convoys:
            p = self.price(c, c.target, c.home.pos) if c.target.name in index and c.status != "lost" else None
            rows.append({
                "convoy": c.name,
                "id": c.id,
                "field": c.target.name,
                "status": c.status,
                "perDay": round(p["rate"] * config.DAY_TICKS, 1) if p else 0.0,
                "loss": round(p["loss"], 3) if p else None,
            })
        return {**self._summary, "assignments": rows}
