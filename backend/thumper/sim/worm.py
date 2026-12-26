"""Sandworms. Each worm carries HIDDEN variables (hunger, sensitivity, territory, speed)
that the predictor never sees. It only gets noisy vibration readings and past sightings,
which is why prediction is a learning problem and not a lookup of the rules."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .. import config
from .terrain import Terrain


@dataclass
class Worm:
    id: int
    x: float
    y: float
    # --- hidden variables ---
    hunger: float
    hunger_rate: float
    sensitivity: float
    speed: float
    home: tuple[int, int]
    territory: float
    # --- state ---
    state: str = "roaming"  # roaming | hunting | resting
    rest: int = 0
    target: tuple[int, int] | None = field(default=None)

    @property
    def tile(self) -> tuple[int, int]:
        return (int(round(self.x)), int(round(self.y)))

    def _pick_roam_target(self, terrain: Terrain, rng: np.random.Generator) -> None:
        for _ in range(20):
            angle = rng.uniform(0, 2 * math.pi)
            dist = rng.uniform(0, self.territory)
            tx = int(round(self.home[0] + dist * math.cos(angle)))
            ty = int(round(self.home[1] + dist * math.sin(angle)))
            if terrain.is_sand(tx, ty):
                self.target = (tx, ty)
                return
        self.target = self.home

    def _sense(self, vibration: np.ndarray, terrain: Terrain) -> tuple[tuple[int, int], float]:
        cx, cy = self.tile
        r = config.WORM_SENSE_RADIUS
        x0, x1 = max(0, cx - r), min(terrain.width, cx + r + 1)
        y0, y1 = max(0, cy - r), min(terrain.height, cy + r + 1)
        window = np.where(terrain.sand[y0:y1, x0:x1], vibration[y0:y1, x0:x1], 0.0)
        iy, ix = np.unravel_index(int(np.argmax(window)), window.shape)
        return (x0 + int(ix), y0 + int(iy)), float(window[iy, ix])

    def _move_toward(self, target: tuple[int, int], speed: float, terrain: Terrain) -> None:
        dx, dy = target[0] - self.x, target[1] - self.y
        dist = math.hypot(dx, dy)
        if dist < 1e-6:
            return
        step = min(speed, dist)
        for nx, ny in (
            (self.x + dx / dist * step, self.y + dy / dist * step),
            (self.x + math.copysign(step, dx), self.y),
            (self.x, self.y + math.copysign(step, dy)),
        ):
            if terrain.is_sand(int(round(nx)), int(round(ny))):
                self.x, self.y = nx, ny
                return
        self.target = None  # stuck against rock: pick a new goal next tick

    def step(self, vibration: np.ndarray, terrain: Terrain, rng: np.random.Generator) -> bool:
        """Advance one tick. Returns True if the worm surfaces (emerges) this tick."""
        self.hunger = min(1.0, self.hunger + self.hunger_rate)
        if self.rest > 0:
            self.rest -= 1
            if self.rest == 0:
                self.state = "roaming"
            return False

        spot, strength = self._sense(vibration, terrain)
        if strength * (0.4 + self.hunger) > self.sensitivity:
            self.state, self.target = "hunting", spot
        elif self.state == "hunting" or self.target is None or math.dist(self.tile, self.target) < 1:
            self.state = "roaming"
            self._pick_roam_target(terrain, rng)

        speed = self.speed * (1.6 if self.state == "hunting" else 1.0)
        self._move_toward(self.target or self.home, speed, terrain)

        if self.state == "hunting" and self.target and math.dist((self.x, self.y), self.target) < 1.0:
            self.hunger = 0.0
            self.rest = config.WORM_REST_TICKS
            self.state, self.target = "resting", None
            return True
        return False

    def to_dict(self) -> dict:
        """God view only (for judges / debugging). Never fed to the predictor."""
        return {"id": self.id, "x": round(self.x, 2), "y": round(self.y, 2), "state": self.state, "hunger": round(self.hunger, 2)}


def spawn_worms(terrain: Terrain, rng: np.random.Generator, count: int = config.WORM_COUNT) -> list[Worm]:
    sand = np.argwhere(terrain.sand & (terrain.sand_depth > 0.4))
    if len(sand) == 0:
        sand = np.argwhere(terrain.sand)
    worms = []
    for i in range(count):
        y, x = sand[rng.integers(len(sand))]
        worms.append(
            Worm(
                id=i + 1,
                x=float(x),
                y=float(y),
                hunger=float(rng.uniform(0.2, 0.7)),
                hunger_rate=float(rng.uniform(0.002, 0.006)),
                sensitivity=float(rng.uniform(0.45, 0.75)),
                speed=float(rng.uniform(0.35, 0.6)),
                home=(int(x), int(y)),
                territory=float(rng.uniform(8, 15)),
            )
        )
    return worms
