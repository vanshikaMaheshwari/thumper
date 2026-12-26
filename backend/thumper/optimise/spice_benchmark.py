"""Does the spice optimiser actually deliver more than the naive dispatcher?

Runs the same worlds twice, once per dispatch mode (same seed, same worms), and counts the
spice that really reached the sietches and the harvesters lost on the way. Uses the rule
risk model so a run takes seconds rather than minutes.

    python -m thumper.optimise.spice_benchmark
"""

from __future__ import annotations

import argparse

from .. import config
from ..predict.model import BaselineRiskModel
from ..sim.world import World

SEEDS = list(range(21, 33))


def run(seed: int, mode: str, ticks: int) -> dict:
    old = config.SPICE_ASSIGNMENT
    config.SPICE_ASSIGNMENT = mode
    try:
        w = World(seed=seed, model=BaselineRiskModel())
        lost = 0
        for _ in range(ticks):
            w.step()
            lost += sum(1 for e in w.events if e["kind"] == "convoy_lost" and e.get("convoy", 0) <= len(w.spice.convoys))
            w.clear_events()
        delivered = sum(e.amount for e in w.ledger.entries if e.kind == "spice")
        return {"delivered": delivered, "lost": lost}
    finally:
        config.SPICE_ASSIGNMENT = old


def compare(seeds: list[int], ticks: int) -> dict:
    out = {}
    for mode in ("nearest", "optimise"):
        runs = [run(s, mode, ticks) for s in seeds]
        out[mode] = {
            "delivered_kg": round(sum(r["delivered"] for r in runs), 1),
            "harvesters_lost": sum(r["lost"] for r in runs),
            "per_seed_kg": [round(r["delivered"]) for r in runs],
        }
    wins = sum(o > n for o, n in zip(out["optimise"]["per_seed_kg"], out["nearest"]["per_seed_kg"]))
    out["optimise_wins"] = f"{wins}/{len(seeds)} seeds"
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ticks", type=int, default=1500)
    args = parser.parse_args()
    import json

    print(json.dumps(compare(SEEDS, args.ticks), indent=2))
