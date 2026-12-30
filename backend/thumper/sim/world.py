"""World state and the tick loop: vibration, worms, thumpers, convoys, risk and the ledger."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .. import config
from ..ledger.anomaly import detect
from ..ledger.chain import Ledger
from ..pathing.astar import Pos
from ..pathing.planner import Planner
from ..predict.features import Observation, SensorMemory
from ..predict.model import BaselineRiskModel, RiskModel, load_model
from .terrain import Site, generate_terrain
from .spice_ops import SpiceOps
from .water_net import WaterNetwork
from .worm import spawn_worms

CONVOY_NAMES = ["Convoy Amber", "Convoy Basalt", "Convoy Cinder", "Convoy Dusk", "Convoy Ebon", "Convoy Flint"]
TANKER_NAMES = ["Tanker Oasis", "Tanker Rain", "Tanker Dew", "Tanker Mist"]


def divergence(old: list[Pos], new: list[Pos]) -> int:
    """How many tiles of `new` are more than one tile away from every tile of `old`."""
    old_set = set(old)
    return sum(
        1
        for x, y in new
        if not any((x + dx, y + dy) in old_set for dx in (-1, 0, 1) for dy in (-1, 0, 1))
    )


@dataclass
class Thumper:
    id: int
    x: int
    y: int
    ttl: int = config.THUMPER_TTL

    def to_dict(self) -> dict:
        return {"id": self.id, "x": self.x, "y": self.y, "ttl": self.ttl}


@dataclass
class Convoy:
    """A spice harvester (home = a town, target = a spice field) or a water tanker
    (home = the wind-trap station, target = the town it is delivering to)."""

    id: int
    name: str
    kind: str  # "spice" | "water"
    home: Site
    target: Site
    path: list[Pos]
    idx: int = 0
    heading: str = "outbound"  # outbound (home -> target) | return (target -> home)
    status: str = "moving"  # moving | harvesting | idle | lost
    timer: int = 0
    cargo: float = 0.0
    reroutes: int = 0
    planned_risk: float = 0.0  # max risk on the route when it was last planned
    last_reroute_tick: int = -10**6
    extra: dict = field(default_factory=dict)

    @property
    def pos(self) -> Pos:
        return self.path[self.idx]

    @property
    def remaining(self) -> list[Pos]:
        return self.path[self.idx :]

    @property
    def destination(self) -> Pos:
        return self.target.pos if self.heading == "outbound" else self.home.pos

    def to_dict(self) -> dict:
        x, y = self.pos
        return {
            "id": self.id,
            "name": self.name,
            "kind": self.kind,
            "target": self.target.name,
            "x": x,
            "y": y,
            "status": self.status,
            "heading": self.heading,
            "cargo": round(self.cargo, 1),
            "reroutes": self.reroutes,
            "path": [list(p) for p in self.remaining] if self.status == "moving" else [],
        }


class World:
    def __init__(self, seed: int = config.DEFAULT_SEED, model: RiskModel | None = None):
        self.seed = seed
        self.rng = np.random.default_rng(seed)
        self.terrain = generate_terrain(seed)
        self.planner = Planner(self.terrain)
        self.model: RiskModel = model or load_model()
        # Both risk models stay loaded so the UI can switch between them live.
        self.models: dict[str, RiskModel] = {"rule": BaselineRiskModel()}
        if not isinstance(self.model, BaselineRiskModel):
            self.models["ml"] = self.model
        else:
            self.models["rule"] = self.model
        self.tick = 0
        h, w = self.terrain.height, self.terrain.width
        self._ys, self._xs = np.mgrid[0:h, 0:w]
        self.vibration = np.zeros((h, w))
        self.sensors = SensorMemory((h, w))
        self.worms = spawn_worms(self.terrain, self.rng)
        self.thumpers: list[Thumper] = []
        self._next_thumper = 1
        self.sightings: list[dict] = []  # {"x", "y", "tick"}
        self.events: list[dict] = []
        self.event_log: list[dict] = []
        self.ledger = Ledger()
        self.flagged: dict[int, dict] = {}  # ledger index -> why the detector flagged it
        self._announced: set[int] = set()
        self._skim_rng = np.random.default_rng(seed + 77)  # separate, so skims don't change worm noise

        self.observation = self.observe()
        self.risk = self.model.predict_grid(self.observation)
        self.usual_risk = self.risk.copy()  # slow average of predictions: how risky a tile usually is
        self._sync_planner()
        self.water = WaterNetwork(self)
        self.convoys: list[Convoy] = []
        n_spice = max(1, min(len(CONVOY_NAMES), config.SPICE_CONVOY_COUNT))
        for i, name in enumerate(CONVOY_NAMES[:n_spice]):
            home = self.terrain.sietches[i % len(self.terrain.sietches)]
            first = self.terrain.fields[i % len(self.terrain.fields)]  # replaced by the optimiser below
            self.convoys.append(Convoy(id=i + 1, name=name, kind="spice", home=home, target=first, path=[home.pos]))
        self.spice = SpiceOps(self)
        station = self.terrain.reservoir
        for name in TANKER_NAMES[: config.TANKER_COUNT]:
            c = Convoy(id=len(self.convoys) + 1, name=name, kind="water", home=station, target=station,
                       path=[station.pos], status="idle")
            self.convoys.append(c)
            self.water.dispatch(c)
        self.spice.step()  # price every convoy-field pairing and send the harvesters out
        for c in self.convoys:
            if c.kind == "spice" and len(c.path) == 1:
                self._head_to(c, "outbound")

    # ---------- events ----------
    def emit(self, kind: str, message: str, **data) -> None:
        event = {"tick": self.tick, "kind": kind, "message": message, **data}
        self.events.append(event)
        self.event_log.append(event)
        del self.event_log[:-200]

    # ---------- sensing ----------
    def _gaussian(self, x: float, y: float, sigma: float) -> np.ndarray:
        return np.exp(-((self._xs - x) ** 2 + (self._ys - y) ** 2) / (2 * sigma**2))

    def _vibration_sources(self) -> list[tuple[float, float, float]]:
        sources = [(t.x, t.y, config.THUMPER_VIBRATION) for t in self.thumpers]
        for c in self.convoys:
            if c.status == "moving":
                sources.append((*c.pos, config.CONVOY_VIBRATION))
            elif c.status == "harvesting":
                sources.append((*c.pos, config.HARVEST_VIBRATION))
        return sources

    def _update_vibration(self) -> None:
        fresh = np.zeros_like(self.vibration)
        for x, y, strength in self._vibration_sources():
            sigma = 2.5 + 3.0 * float(self.terrain.sand_depth[int(y), int(x)])
            fresh += strength * self._gaussian(x, y, sigma)
        fresh[self.terrain.rock] *= config.ROCK_DAMPING
        p = config.VIBRATION_PERSISTENCE
        self.vibration = p * self.vibration + (1 - p) * fresh

    def sighting_recency(self) -> np.ndarray:
        recency = np.zeros_like(self.vibration)
        for s in self.sightings:
            age = self.tick - s["tick"]
            recency = np.maximum(
                recency, math.exp(-age / config.SIGHTING_DECAY_TICKS) * self._gaussian(s["x"], s["y"], config.SIGHTING_RADIUS)
            )
        return recency

    def quiet_ticks(self) -> np.ndarray:
        """Ticks since a worm last surfaced within QUIET_RADIUS, scaled 0..1 (1 = long ago)."""
        cap = config.SIGHTING_MEMORY_TICKS
        age = np.full(self.vibration.shape, float(cap))
        r2 = config.QUIET_RADIUS**2
        for s in self.sightings:
            near = (self._xs - s["x"]) ** 2 + (self._ys - s["y"]) ** 2 <= r2
            age[near] = np.minimum(age[near], self.tick - s["tick"])
        return np.clip(age / cap, 0, 1)

    def observe(self) -> Observation:
        """Noisy sensor view of the world. This is ALL the predictor gets."""
        noisy = np.clip(self.vibration + self.rng.normal(0, config.SENSOR_NOISE_STD, self.vibration.shape), 0, None)
        temporal = self.sensors.record(self.tick, noisy)
        return Observation(
            vibration=noisy,
            sand_depth=self.terrain.sand_depth,
            spice=self.terrain.spice,
            sighting_recency=self.sighting_recency(),
            rock=self.terrain.rock,
            quiet_ticks=self.quiet_ticks(),
            **temporal,
        )

    # ---------- actions ----------
    def drop_thumper(self, x: int, y: int) -> Thumper:
        if not self.terrain.is_sand(x, y):
            raise ValueError("Thumpers only work on open sand. Pick a sand tile.")
        t = Thumper(self._next_thumper, x, y)
        self._next_thumper += 1
        self.thumpers.append(t)
        self.emit("thumper", f"Thumper #{t.id} dropped at ({x}, {y})", x=x, y=y)
        # A thumper changes risk sharply near it: sense now and replan everyone at once.
        self._update_vibration()
        self._refresh_risk()
        for c in self.convoys:
            self._maybe_replan(c, force=True)
        self.spice.dirty = True  # re-price the fields: one may now be too dangerous
        return t

    @property
    def model_key(self) -> str:
        return next(k for k, m in self.models.items() if m is self.model)

    def set_model(self, key: str) -> str:
        """Switch the risk model live: the heatmap, routes and spice plan all follow."""
        if key not in self.models:
            raise ValueError(f"no {key!r} model here; available: {', '.join(self.models)}")
        if self.models[key] is not self.model:
            self.model = self.models[key]
            self._refresh_risk()
            self.usual_risk = self.risk.copy()  # the two models' risk scales differ: start the average afresh
            self._sync_planner()
            for c in self.convoys:
                self._maybe_replan(c, force=True)
            self.spice.dirty = True
            label = "the trained ML model" if key == "ml" else "the hand-written rule"
            self.emit("model", f"Risk now predicted by {label}")
        return key

    def harvest_amount(self, field) -> float:
        """kg of spice one harvesting stint at this field yields."""
        return round(20 + 80 * float(self.terrain.spice[field.y, field.x]), 1)

    def drought(self, factor: float) -> dict:
        return self.water.drought(factor)

    # ---------- convoys ----------
    def _max_risk(self, path: list[Pos]) -> float:
        return max((float(self.risk[y, x]) for x, y in path), default=0.0)

    def _set_route(self, c: Convoy, path: list[Pos]) -> None:
        c.path, c.idx = path, 0
        c.planned_risk = self._max_risk(path)

    def _maybe_replan(self, c: Convoy, force: bool = False) -> None:
        if c.status != "moving" or len(c.remaining) < 2:
            return
        spiked = self._max_risk(c.remaining) > c.planned_risk + config.RISK_SPIKE
        if not (force or spiked or self.tick % config.REPLAN_EVERY == 0):
            return
        # Right after a reroute, ignore flickering risk unless danger is right ahead.
        cooling = self.tick - c.last_reroute_tick < config.REROUTE_COOLDOWN
        if cooling and not force and self._max_risk(c.remaining[: config.DANGER_LOOKAHEAD]) < config.DANGER_RISK:
            return
        better = self.planner.replan(c.remaining, c.destination, self.risk, key=c.id)
        if better is None:
            c.planned_risk = self._max_risk(c.remaining)
            return
        major = divergence(c.remaining, better) > config.MINOR_DETOUR_TILES
        self._set_route(c, better)
        if major:  # a tile or two of adjustment isn't worth announcing
            c.reroutes += 1
            c.last_reroute_tick = self.tick
            self.emit("reroute", f"{c.name} rerouted around predicted worm risk", convoy=c.id)

    def _head_to(self, c: Convoy, heading: str) -> None:
        c.heading, c.status = heading, "moving"
        self._set_route(c, self.planner.plan(c.pos, c.destination, self.risk) or [c.pos])

    def _step_convoy(self, c: Convoy) -> None:
        if c.status == "lost":
            c.timer -= 1
            if c.timer <= 0:
                c.cargo = 0.0
                self._set_route(c, [c.home.pos])
                self.emit("respawn", f"{c.name} relaunched from {c.home.name}", convoy=c.id)
                if c.kind == "water":
                    c.status = "idle"
                else:
                    self.spice.dispatch(c)
            return
        if c.status == "idle":  # a tanker waiting at the station for its next load
            self.water.dispatch(c)
            return
        if c.status == "harvesting":
            c.timer -= 1
            if c.timer <= 0:
                c.cargo = self.harvest_amount(c.target)
                self._head_to(c, "return")
            return

        self._maybe_replan(c)
        if self.tick % config.CONVOY_MOVE_EVERY == 0 and c.idx < len(c.path) - 1:
            c.idx += 1
        if c.pos != c.destination:
            return
        if c.kind == "spice":
            if c.heading == "outbound":
                c.status, c.timer = "harvesting", config.HARVEST_TICKS
            else:
                delivered = self._arrived(c)
                self.water.town(c.home.name).spice += delivered
                self._record(c, c.target.name, c.home.name, delivered, "kg")
                self.emit("delivery", f"{c.name} delivered {delivered:.0f} kg spice to {c.home.name}", convoy=c.id)
                c.cargo = 0.0
                self.spice.dispatch(c)
        elif c.heading == "outbound":  # tanker reached its town
            delivered = self._arrived(c)
            self.water.unload(c, delivered)
            self._record(c, c.home.name, c.target.name, delivered, "L")
            self.emit("water_delivery", f"{c.name} delivered {delivered:.0f} L to {c.target.name}", convoy=c.id)
            c.cargo = 0.0
            self._head_to(c, "return")
        else:  # tanker back at the station
            c.status = "idle"
            self.water.dispatch(c)

    # ---------- ledger ----------
    def _arrived(self, c: Convoy) -> float:
        """What actually arrives: a small honest road loss, or, sometimes, a skimmed load."""
        if self._skim_rng.random() < config.SKIM_PROBABILITY:
            keep = self._skim_rng.uniform(*config.SKIM_KEEPS)
        else:
            keep = 1 - self._skim_rng.uniform(*config.ROAD_LOSS)
        return round(c.cargo * keep, 1)

    def _record(self, c: Convoy, sender: str, receiver: str, delivered: float, unit: str) -> None:
        self.ledger.append(c.kind, sender, receiver, delivered, unit, self.tick, convoy=c.name, loaded=c.cargo)

    def audit(self) -> dict[int, dict]:
        """Run the anomaly detector over the whole ledger now (headless runs and tests).
        The live server runs detect() in a background thread instead, then apply_flags()."""
        return self.apply_flags(detect(self.ledger.entries))

    def apply_flags(self, flags: dict[int, dict]) -> dict[int, dict]:
        # Refitting can drop a borderline flag and bring it back; announce each record once.
        for index in sorted(set(flags) - self._announced):
            self.emit("anomaly", f"Ledger #{index} flagged: {flags[index]['reason']}", index=index)
            self._announced.add(index)
        self.flagged = flags
        return flags

    # ---------- tick ----------
    def _refresh_risk(self) -> None:
        self.observation = self.observe()
        self.risk = self.model.predict_grid(self.observation)
        a = 1.0 / config.SLOW_RISK_TICKS
        self.usual_risk = (1 - a) * self.usual_risk + a * self.risk
        self._sync_planner()

    def _sync_planner(self) -> None:
        """Arrival-time planning: far tiles are priced by their usual risk, near ones by risk now."""
        self.planner.usual_risk = self.usual_risk if config.ARRIVAL_PLANNING else None

    def step(self) -> None:
        # self.events accumulates until the server broadcasts it and calls clear_events(),
        # so events from REST actions between ticks are not lost.
        self.tick += 1

        if self.tick % config.DAY_TICKS == 0:
            # End of day: publish the ledger's head hash outside the server, so an insider
            # who rewrites history and recomputes every hash can't match it any more.
            fp = self.ledger.publish(self.tick, self.tick // config.DAY_TICKS)
            if fp:
                self.emit(
                    "ledger_publish",
                    f"Day {fp.day} ledger fingerprint {fp.hash[:8]} sent to every sietch (covers records #0–#{fp.index})",
                )

        for t in self.thumpers:
            t.ttl -= 1
        for t in [t for t in self.thumpers if t.ttl <= 0]:
            self.emit("thumper_end", f"Thumper #{t.id} went quiet")
        self.thumpers = [t for t in self.thumpers if t.ttl > 0]

        self._update_vibration()

        for worm in self.worms:
            if worm.step(self.vibration, self.terrain, self.rng):
                self._on_emergence(worm.x, worm.y)

        self.sightings = [s for s in self.sightings if self.tick - s["tick"] <= config.SIGHTING_MEMORY_TICKS]
        self._refresh_risk()
        self.water.step()
        self.spice.step()
        for c in self.convoys:
            self._step_convoy(c)

    def _on_emergence(self, x: float, y: float) -> None:
        sx, sy = int(round(x)), int(round(y))
        self.sightings.append({"x": sx, "y": sy, "tick": self.tick})
        self.emit("sighting", f"Worm surfaced at ({sx}, {sy})", x=sx, y=sy)
        for t in list(self.thumpers):
            if math.dist((t.x, t.y), (x, y)) <= config.WORM_KILL_RADIUS:
                self.thumpers.remove(t)
                self.emit("thumper_eaten", f"Thumper #{t.id} swallowed: the decoy worked")
        for c in self.convoys:
            if c.status not in ("lost", "idle") and math.dist(c.pos, (x, y)) <= config.WORM_KILL_RADIUS:
                if c.kind == "water":
                    self.water.tanker_lost(c)
                unit = "kg spice" if c.kind == "spice" else "L water"
                c.status, c.timer = "lost", config.RESPAWN_TICKS
                self.emit("convoy_lost", f"{c.name} was swallowed with {c.cargo:.0f} {unit}", convoy=c.id)

    def clear_events(self) -> None:
        self.events = []

    # ---------- serialisation ----------
    def init_message(self) -> dict:
        return {**self.tick_message(), "type": "init", "seed": self.seed, "model": self.model.name, "terrain": self.terrain.to_dict()}

    def tick_message(self) -> dict:
        return {
            "type": "tick",
            "tick": self.tick,
            "risk": np.round(self.risk, 2).ravel().tolist(),
            "convoys": [c.to_dict() for c in self.convoys],
            "thumpers": [t.to_dict() for t in self.thumpers],
            "sightings": [s for s in self.sightings if self.tick - s["tick"] <= 60],
            "worms": [w.to_dict() for w in self.worms],  # god view; the UI hides it by default
            "events": self.events,
            "ledgerSize": len(self.ledger.entries),
            "flaggedCount": len(self.flagged),
            "published": self.ledger.published[-1].to_dict() if self.ledger.published else None,
            "towns": [t.to_dict() for t in self.water.towns],
            "water": self.water.summary(),
            "spice": self.spice.summary(),
            "model": self.model.name,
            "modelKey": self.model_key,
            "models": list(self.models),
        }
