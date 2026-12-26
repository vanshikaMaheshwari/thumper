"""Generate labelled history for the worm-risk model by running the simulation headless.

Each row is what a sensor at one tile saw at tick t (noisy vibration, sand depth, spice,
sighting recency) plus the label: did a worm surface within LABEL_RADIUS tiles during
the next HORIZON ticks? Hidden worm variables are never written.

    python -m thumper.predict.history --ticks 4000 --out data/history.csv
"""

from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path

import numpy as np

from .features import FEATURE_NAMES
from .model import BaselineRiskModel

HORIZON = 15
LABEL_RADIUS = 2.0
SAMPLES_PER_TICK = 60
THUMPER_EVERY = 40  # random thumpers keep worms active, like judges in the demo


def generate(ticks: int = 4000, seed: int = 1) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (X, y, baseline_risk) arrays for `ticks` of simulated history."""
    from ..sim.world import World  # local import: world imports predict.model

    world = World(seed=seed, model=BaselineRiskModel())
    rng = np.random.default_rng(seed + 1000)
    sand = np.argwhere(world.terrain.sand)  # (y, x) rows
    rows: list[tuple[int, int, int, np.ndarray, float]] = []  # tick, x, y, features, baseline
    emergences: list[tuple[int, int, int]] = []  # tick, x, y

    for _ in range(ticks):
        if world.tick % THUMPER_EVERY == 0:
            y, x = sand[rng.integers(len(sand))]
            world.drop_thumper(int(x), int(y))
        world.step()
        emergences += [(e["tick"], e["x"], e["y"]) for e in world.events if e["kind"] == "sighting"]
        world.clear_events()

        feats = world.observation.features()
        for y, x in sand[rng.choice(len(sand), SAMPLES_PER_TICK, replace=False)]:
            i = y * world.terrain.width + x
            rows.append((world.tick, int(x), int(y), feats[i], float(world.risk[y, x])))

    by_tick: dict[int, list[tuple[int, int]]] = {}
    for t, x, y in emergences:
        by_tick.setdefault(t, []).append((x, y))

    X = np.array([r[3] for r in rows])
    base = np.array([r[4] for r in rows])
    y_label = np.zeros(len(rows), dtype=int)
    for k, (t, x, y, _, _) in enumerate(rows):
        for dt in range(1, HORIZON + 1):
            if any(math.dist((x, y), e) <= LABEL_RADIUS for e in by_tick.get(t + dt, ())):
                y_label[k] = 1
                break
    return X, y_label, base


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ticks", type=int, default=4000)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--out", type=Path, default=Path("data/history.csv"))
    args = parser.parse_args()

    X, y, base = generate(args.ticks, args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([*FEATURE_NAMES, "baseline_risk", "emerged"])
        for row, b, label in zip(X, base, y):
            writer.writerow([*np.round(row, 4), round(b, 4), label])
    print(f"wrote {len(y)} rows ({y.sum()} positive, {100 * y.mean():.2f}%) to {args.out}")


if __name__ == "__main__":
    main()
