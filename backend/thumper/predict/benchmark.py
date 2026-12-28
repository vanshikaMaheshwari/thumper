"""Downstream benchmark: does a better risk map actually save convoys?

Runs the full simulation (worms, thumpers, A* convoys) on several seeds with each risk
model plugged into the same planner, and counts convoys swallowed and spice delivered.

    python -m thumper.predict.benchmark                 # 12 worlds, ~25 minutes with the ML model
    python -m thumper.predict.benchmark --seeds 21 22    # quicker look
    python -m thumper.predict.benchmark --planners       # rule/ML x now/arrival-time, in parallel
"""

from __future__ import annotations

import argparse
import json

import numpy as np

from .. import config
from .model import BaselineRiskModel, RiskModel, load_model

THUMPER_EVERY = 40
BENCHMARK_SEEDS = list(range(21, 33))  # 12 worlds never used in training


class NoRiskModel:
    """Reference point: shortest paths that ignore worms entirely."""

    name = "no-risk"

    def predict_grid(self, obs):
        return np.zeros_like(obs.vibration)


def run(model: RiskModel, seed: int, ticks: int) -> dict:
    from ..sim.world import World

    world = World(seed=seed, model=model)
    # Thumper placement uses its own RNG so every model faces the same drops.
    rng = np.random.default_rng(seed + 5000)
    sand = np.argwhere(world.terrain.sand)
    lost = delivered = 0
    spice = 0.0
    reroutes = 0
    for _ in range(ticks):
        if world.tick % THUMPER_EVERY == 0:
            y, x = sand[rng.integers(len(sand))]
            world.drop_thumper(int(x), int(y))
        world.step()
        for e in world.events:
            if e["kind"] == "convoy_lost":
                lost += 1
            elif e["kind"] == "reroute":
                reroutes += 1
            elif e["kind"] == "delivery":
                delivered += 1
        world.clear_events()
    spice = sum(e.amount for e in world.ledger.entries if e.kind == "spice")
    return {"lost": lost, "delivered": delivered, "spice_kg": round(spice, 1), "reroutes": reroutes}


def _planner_job(job: tuple[str, bool, int, int]) -> tuple[str, bool, int, dict]:
    """One (model, planner, seed) run, in its own process."""
    model_key, arrival, seed, ticks = job
    config.ARRIVAL_PLANNING = arrival
    model = BaselineRiskModel() if model_key == "rule" else load_model()
    return model_key, arrival, seed, run(model, seed, ticks)


def compare_planners(seeds: list[int], ticks: int) -> dict:
    """Does planning with ARRIVAL-time risk save convoys? Same worlds, same thumper drops."""
    from concurrent.futures import ProcessPoolExecutor

    keys = ["rule"] + (["ml"] if load_model().name.startswith("ml:") else [])
    jobs = [(k, a, s, ticks) for k in keys for a in (False, True) for s in seeds]
    out: dict = {}
    with ProcessPoolExecutor() as pool:
        for key, arrival, seed, r in pool.map(_planner_job, jobs):
            name = f"{key} / {'arrival-time' if arrival else 'risk now'}"
            agg = out.setdefault(name, {"convoys_lost": 0, "deliveries": 0, "spice_kg": 0.0, "reroutes": 0, "per_seed_lost": []})
            agg["convoys_lost"] += r["lost"]
            agg["deliveries"] += r["delivered"]
            agg["spice_kg"] = round(agg["spice_kg"] + r["spice_kg"], 1)
            agg["reroutes"] += r["reroutes"]
            agg["per_seed_lost"].append(r["lost"])
    return {"ticks_per_seed": ticks, "seeds": seeds, "results": out}


def compare(models: list[RiskModel], seeds: list[int], ticks: int) -> dict:
    out = {}
    for m in models:
        runs = [run(m, s, ticks) for s in seeds]
        total_ticks = ticks * len(seeds)
        out[m.name] = {
            "convoys_lost": sum(r["lost"] for r in runs),
            "lost_per_1000_ticks": round(1000 * sum(r["lost"] for r in runs) / total_ticks, 2),
            "deliveries": sum(r["delivered"] for r in runs),
            "spice_kg": round(sum(r["spice_kg"] for r in runs), 1),
            "per_seed_lost": [r["lost"] for r in runs],
        }
        print(f"  {m.name:28s} lost {out[m.name]['convoys_lost']:3d}  delivered {out[m.name]['deliveries']:3d}", flush=True)
    return {"ticks_per_seed": ticks, "seeds": seeds, "lambda": config.LAMBDA, "results": out}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ticks", type=int, default=1500)
    parser.add_argument("--seeds", type=int, nargs="+", default=BENCHMARK_SEEDS)
    parser.add_argument("--planners", action="store_true", help="compare risk-now vs arrival-time planning")
    args = parser.parse_args()
    if args.planners:
        print(json.dumps(compare_planners(args.seeds, args.ticks), indent=2))
        return
    models: list[RiskModel] = [NoRiskModel(), BaselineRiskModel()]
    ml = load_model()
    if ml.name.startswith("ml:"):
        models.append(ml)
    else:
        print("No trained model found; run `python -m thumper.predict.train` first to include it.")
    print(json.dumps(compare(models, args.seeds, args.ticks), indent=2))


if __name__ == "__main__":
    main()
