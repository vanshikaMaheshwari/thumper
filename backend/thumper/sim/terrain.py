"""Terrain: sand depth, rock, impassable mountains and spice density on a grid.

Arrays are indexed [y, x]; positions everywhere else are (x, y) tuples.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

import numpy as np

from .. import config
from .noise import perlin

ROCK_LEVEL = 0.68
MOUNTAIN_LEVEL = 0.9

SIETCH_SPOTS = [(4, 4), (55, 4), (4, 35), (55, 35)]
SIETCH_NAMES = ["Sietch Kaal", "Sietch Ombra", "Sietch Varo", "Sietch Imri"]
FIELD_NAMES = ["Red Flats", "Ember Basin", "Glass Dunes", "Saffron Reach", "Cinder Sink", "Hollow Drift"]
RESERVOIR_NAME = "Wind-trap Station"


@dataclass
class Site:
    name: str
    x: int
    y: int

    @property
    def pos(self) -> tuple[int, int]:
        return (self.x, self.y)

    def to_dict(self) -> dict:
        return {"name": self.name, "x": self.x, "y": self.y}


@dataclass
class Terrain:
    width: int
    height: int
    elevation: np.ndarray
    sand_depth: np.ndarray
    spice: np.ndarray
    rock: np.ndarray
    blocked: np.ndarray
    sietches: list[Site]
    fields: list[Site]
    reservoir: Site

    @property
    def passable(self) -> np.ndarray:
        return ~self.blocked

    @property
    def sand(self) -> np.ndarray:
        """Open sand: where worms can travel."""
        return ~self.rock & ~self.blocked

    def in_bounds(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def is_sand(self, x: int, y: int) -> bool:
        return self.in_bounds(x, y) and bool(self.sand[y, x])

    def to_dict(self) -> dict:
        def flat(a: np.ndarray, digits: int = 2) -> list:
            return np.round(a.astype(float), digits).ravel().tolist()

        return {
            "width": self.width,
            "height": self.height,
            "sandDepth": flat(self.sand_depth),
            "spice": flat(self.spice),
            "rock": self.rock.astype(int).ravel().tolist(),
            "blocked": self.blocked.astype(int).ravel().tolist(),
            "sietches": [s.to_dict() for s in self.sietches],
            "fields": [f.to_dict() for f in self.fields],
            "reservoir": self.reservoir.to_dict(),
        }


def _plateau(rock: np.ndarray, blocked: np.ndarray, x: int, y: int, r: int = 2) -> None:
    h, w = rock.shape
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h and dx * dx + dy * dy <= r * r + 1:
                rock[ny, nx] = True
                blocked[ny, nx] = False


def reachable_from(blocked: np.ndarray, start: tuple[int, int]) -> np.ndarray:
    """4-connected flood fill over passable tiles."""
    h, w = blocked.shape
    seen = np.zeros_like(blocked, dtype=bool)
    sx, sy = start
    if blocked[sy, sx]:
        return seen
    seen[sy, sx] = True
    queue = deque([start])
    while queue:
        x, y = queue.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h and not seen[ny, nx] and not blocked[ny, nx]:
                seen[ny, nx] = True
                queue.append((nx, ny))
    return seen


def _carve(blocked: np.ndarray, a: tuple[int, int], b: tuple[int, int]) -> None:
    x, y = a
    while (x, y) != b:
        blocked[y, x] = False
        if x != b[0]:
            x += 1 if b[0] > x else -1
        elif y != b[1]:
            y += 1 if b[1] > y else -1
    blocked[y, x] = False


def _ensure_connected(blocked: np.ndarray, sietches: list[Site]) -> None:
    home = sietches[0].pos
    for site in sietches[1:]:
        if not reachable_from(blocked, home)[site.y, site.x]:
            _carve(blocked, site.pos, home)
    # Pockets nobody can reach are useless: fill them in.
    blocked |= ~reachable_from(blocked, home)


def _pick_fields(spice: np.ndarray, sand: np.ndarray, width: int, n: int, min_sep: float = 10.0) -> list[tuple[int, int]]:
    candidates = np.argwhere(sand)
    candidates = [(int(x), int(y)) for y, x in candidates if 14 <= x < width - 14]
    candidates.sort(key=lambda p: -spice[p[1], p[0]])
    picked: list[tuple[int, int]] = []
    while min_sep >= 4 and len(picked) < n:  # crowded map: relax the spacing until n fit
        for x, y in candidates:
            if all((x - px) ** 2 + (y - py) ** 2 >= min_sep**2 for px, py in picked):
                picked.append((x, y))
                if len(picked) == n:
                    break
        min_sep -= 2
    return picked


def generate_terrain(seed: int = config.DEFAULT_SEED, width: int = config.WIDTH, height: int = config.HEIGHT) -> Terrain:
    elevation = perlin(width, height, scale=16, seed=seed)
    rock = elevation > ROCK_LEVEL
    blocked = elevation > MOUNTAIN_LEVEL

    lowness = np.clip((ROCK_LEVEL - elevation) / ROCK_LEVEL, 0, 1)
    sand_depth = np.clip(0.6 * lowness + 0.4 * perlin(width, height, scale=9, seed=seed + 101), 0, 1)
    spice = np.clip((perlin(width, height, scale=7, seed=seed + 202) - 0.5) / 0.5, 0, 1)

    sietches = []
    for name, (x, y) in zip(SIETCH_NAMES, SIETCH_SPOTS):
        x, y = min(x, width - 1), min(y, height - 1)
        _plateau(rock, blocked, x, y)
        sietches.append(Site(name, x, y))
    # The wind-trap station sits on a rock plateau in the middle; tankers fan out from it.
    reservoir = Site(RESERVOIR_NAME, width // 2, height // 2)
    _plateau(rock, blocked, reservoir.x, reservoir.y)
    _ensure_connected(blocked, sietches + [reservoir])
    rock |= blocked

    sand_depth[rock] = 0.0
    spice[rock] = 0.0

    sand = ~rock & ~blocked
    fields = []
    n_fields = max(1, min(len(FIELD_NAMES), config.FIELD_COUNT))
    for name, (x, y) in zip(FIELD_NAMES, _pick_fields(spice, sand, width, n_fields)):
        ys, xs = np.ogrid[0:height, 0:width]
        near = ((xs - x) ** 2 + (ys - y) ** 2 <= 4) & sand
        spice[near] = np.maximum(spice[near], 0.8)
        fields.append(Site(name, x, y))

    return Terrain(width, height, elevation, sand_depth, spice, rock, blocked, sietches, fields, reservoir)
