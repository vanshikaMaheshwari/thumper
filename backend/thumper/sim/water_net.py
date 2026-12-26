"""The water network: towns that drink every tick, a wind-trap station that makes water each
day, and the dispatcher that sends tankers out.

Each "day" (config.DAY_TICKS) the station produces its supply. The max-min LP
(optimise/water.py) turns that supply into a quota per town, giving nothing to towns whose
safest tanker route is currently too risky. The LP reruns at the start of every day, when a
drought changes supply, and when a town is cut off or reconnected. Idle tankers are sent to
the town furthest behind on its quota.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from .. import config
from ..pathing.astar import cheapest_trees, tree_path
from ..optimise.water import Sietch, allocate_reachable, first_come_allocate, worst_share
from .terrain import Site

if TYPE_CHECKING:
    from .world import Convoy, World


@dataclass
class Town:
    site: Site
    population: int
    need: float  # litres per day
    reserve: float
    storage: float
    spice: float = 0.0
    quota: float = 0.0  # today's allocation from the LP
    delivered: float = 0.0  # delivered so far today
    in_transit: float = 0.0
    reachable: bool = True
    route_risk: float = 0.0
    capacity: float = 0.0  # most the tanker fleet can bring here in a day
    dry: bool = False

    @property
    def name(self) -> str:
        return self.site.name

    @property
    def outstanding(self) -> float:
        return max(0.0, self.quota - self.delivered - self.in_transit)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "x": self.site.x,
            "y": self.site.y,
            "need": round(self.need),
            "reserve": round(self.reserve),
            "storage": round(self.storage),
            "quota": round(self.quota),
            "delivered": round(self.delivered),
            "coverage": round(self.quota / self.need, 3) if self.need else 0.0,
            "reachable": self.reachable,
            "routeRisk": round(self.route_risk, 2),
            "spice": round(self.spice, 1),
            "dry": self.dry,
        }


class WaterNetwork:
    def __init__(self, world: World):
        self.world = world
        self.station = world.terrain.reservoir
        self.towns = []
        for site, pop in zip(world.terrain.sietches, config.TOWN_POPULATION):
            need = pop * config.LITRES_PER_PERSON_PER_DAY
            self.towns.append(
                Town(site, pop, need, reserve=need * config.TOWN_START_DAYS, storage=need * config.TOWN_STORAGE_DAYS)
            )
        self.drought_factor = 1.0
        self.stock = 0.0
        self.first_come: dict[str, float] = {}
        self._new_day()

    # ---------- supply and allocation ----------
    @property
    def total_need(self) -> float:
        return sum(t.need for t in self.towns)

    @property
    def daily_supply(self) -> float:
        return config.BASE_SUPPLY_FACTOR * self.total_need * self.drought_factor

    def town(self, name: str) -> Town:
        return next(t for t in self.towns if t.name == name)

    def _new_day(self) -> None:
        self.stock = min(self.stock + self.daily_supply, 2 * self.daily_supply)
        for t in self.towns:
            t.delivered = 0.0
        self.check_reachability(announce=False)
        self.reallocate()

    def reallocate(self) -> None:
        """Run the max-min LP over today's supply and the towns that are reachable now."""
        sietches = [Sietch(t.name, t.need, max(t.capacity, 1.0)) for t in self.towns]
        reachable = {t.name for t in self.towns if t.reachable}
        fair = allocate_reachable(self.daily_supply, sietches, reachable)
        live = [s for s in sietches if s.name in reachable]
        self.first_come = {s.name: 0.0 for s in sietches} | first_come_allocate(self.daily_supply, live)
        for t in self.towns:
            t.quota = fair[t.name]

    def drought(self, factor: float) -> dict:
        self.drought_factor = factor
        self.stock = min(self.stock, self.daily_supply)
        self.reallocate()
        if factor < 1:
            self.world.emit("drought", f"Drought: the wind-trap now makes {self.daily_supply:.0f} L a day ({factor:.0%} of normal)")
        else:
            self.world.emit("drought", "Drought over: water supply back to normal")
        return self.summary()

    # ---------- reachability ----------
    def _route_risk(self, path: list[tuple[int, int]]) -> float:
        risks = sorted((float(self.world.risk[y, x]) for x, y in path), reverse=True)
        top = risks[: config.ROUTE_RISK_TOP_K]
        return sum(top) / len(top) if top else 0.0

    def check_reachability(self, announce: bool = True) -> bool:
        """Re-plan the safest route to every town. Returns True if any town changed state."""
        changed = False
        p = self.world.planner
        # One compiled Dijkstra from the station prices the route to every town at once.
        tree = cheapest_trees([self.station.pos], self.world.terrain.passable, self.world.risk,
                              p.own_vibration, p.lam, p.mu)[0]
        for t in self.towns:
            path = tree_path(tree, self.station.pos, t.site.pos, self.world.terrain.width)
            if path is None:
                risk, ok = 1.0, False
            else:
                risk = self._route_risk(path)
                ok = risk < config.ROUTE_RISK_CAP
                round_trip = 2 * len(path) * config.CONVOY_MOVE_EVERY + 1
                t.capacity = config.TANKER_COUNT * config.TANKER_CAPACITY * config.DAY_TICKS / round_trip
            t.route_risk = risk
            if ok != t.reachable:
                changed = True
                t.reachable = ok
                if announce:
                    if ok:
                        self.world.emit("reconnected", f"{t.name} reachable again; water reallocated")
                    else:
                        self.world.emit("cut_off", f"{t.name} cut off by worm risk; water reallocated")
        return changed

    # ---------- tankers ----------
    def dispatch(self, tanker: Convoy) -> None:
        """Send an idle tanker to the reachable town furthest behind on today's quota."""
        candidates = [t for t in self.towns if t.reachable and t.outstanding >= config.TANKER_MIN_LOAD]
        if not candidates or self.stock < config.TANKER_MIN_LOAD:
            return
        town = max(candidates, key=lambda t: t.outstanding / t.need)
        load = min(config.TANKER_CAPACITY, town.outstanding, self.stock)
        self.stock -= load
        town.in_transit += load
        tanker.cargo = load
        tanker.target = town.site
        self.world._head_to(tanker, "outbound")

    def unload(self, tanker: Convoy, delivered: float) -> None:
        """`delivered` can be less than the tanker's load (road losses, or a skimming crew)."""
        town = self.town(tanker.target.name)
        town.in_transit = max(0.0, town.in_transit - tanker.cargo)
        town.delivered += delivered
        town.reserve = min(town.storage, town.reserve + delivered)
        if town.dry and town.reserve > 0.1 * town.need:
            town.dry = False

    def tanker_lost(self, tanker: Convoy) -> None:
        if tanker.heading == "outbound" and tanker.cargo > 0:
            town = self.town(tanker.target.name)
            town.in_transit = max(0.0, town.in_transit - tanker.cargo)

    # ---------- tick ----------
    def step(self) -> None:
        w = self.world
        if w.tick % config.DAY_TICKS == 0:
            self._new_day()
            w.emit("new_day", f"Day {w.tick // config.DAY_TICKS + 1}: {self.daily_supply:.0f} L shared by the LP")
        elif w.tick % config.REACH_CHECK_EVERY == 0 and self.check_reachability():
            self.reallocate()
        for t in self.towns:
            t.reserve = max(0.0, t.reserve - t.need / config.DAY_TICKS)
            if t.reserve == 0 and not t.dry:
                t.dry = True
                w.emit("dry", f"{t.name} has run out of water")

    def summary(self) -> dict:
        sietches = [Sietch(t.name, t.need, max(t.capacity, 1.0)) for t in self.towns]
        fair = {t.name: t.quota for t in self.towns}
        return {
            "station": self.station.name,
            "day": self.world.tick // config.DAY_TICKS + 1,
            "supply": round(self.daily_supply),
            "need": round(self.total_need),
            "stock": round(self.stock),
            "droughtFactor": self.drought_factor,
            "fairWorstShare": round(worst_share(fair, sietches), 3),
            "firstComeWorstShare": round(worst_share(self.first_come, sietches), 3),
            "firstCome": {k: round(v) for k, v in self.first_come.items()},
        }

