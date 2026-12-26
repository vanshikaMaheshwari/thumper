# Worm-risk model: results (26 Dec 2026)

Numbers for the "why ML if you wrote the rules?" slide. Reproduce with
`python -m thumper.predict.train` (prediction metrics) and
`python -m thumper.predict.benchmark` (convoy losses). Both are deterministic for the
seeds below.

## Setup

- **Training worlds:** seeds 1, 3, 4 (3,000 ticks each, 540,000 tile samples).
- **Prediction test worlds:** seeds 2, 5 (2,000 ticks each). These are new maps with new worms that the model never saw.
- **Convoy benchmark worlds:** seeds 21–32, a separate set of 12 maps, 1,500 ticks each. A
  random thumper drops every 40 ticks, and every model faces the same drops.
- **Label:** did a worm surface within 2 tiles in the next 15 ticks? This is true for about 0.2% of
  tile-ticks.
- **Model:** scikit-learn `HistGradientBoostingClassifier`, small and heavily regularised.
- **Inputs (the model sees ONLY these):** noisy vibration readings now, averaged over 5 and
  20 ticks, their trend, the loudest reading nearby, whether this tile is the local peak, how
  long it has been loud, sand depth, spice, recent sightings, and time since a worm last
  surfaced nearby.
- **Hidden from the model:** worm hunger, sensitivity, territory and true position.

## Prediction: ML beats the rule

| | Baseline rule | ML model |
|---|---|---|
| Average precision (main score for rare events) | 0.087 | **0.196** (2.26×) |
| Hits among the 0.5% of tiles flagged riskiest | 14.0% | **18.5%** |
| Hits among the 2% of tiles flagged riskiest | 6.3% | **6.8%** |
| ROC AUC | 0.899 | 0.895 |

AUC is a tie because it is dominated by thousands of quiet tiles that both models get
right. The difference is at the top of the ranking, which is where routing decisions are made.

## Downstream: convoy losses are a tie

The same A* planner and the same λ were used for every model.

**Current planner** (with the reroute cooldown and minor-detour damping added on 26 Dec):

| Risk model | Convoys lost (12 worlds) | Deliveries |
|---|---|---|
| Baseline rule | 26 | 397 |
| ML model | 27 | 397 |

**Earlier planner** (no cooldown; convoys rerouted on every risk flicker):

| Risk model | Convoys lost (12 worlds) | Deliveries |
|---|---|---|
| Baseline rule | 33 | 392 |
| ML model | 25 | 397 |
| ML, danger zone widened 5×5 | 32 | 362 |
| max(ML, rule) | 32 | 385 |

With the earlier planner, ML looked 24% better. But that planner was handicapping the rule
with constant reroutes. With steadier routing both models land at about 26 losses. A "no risk"
planner that ignores worms lost 19 convoys on 5 of these worlds, against 12 for the rule
and 14 for ML, so using any risk map clearly helps.

## How to say it honestly

- At prediction, ML clearly wins on maps it never saw: 2.3× the average precision.
- Downstream it does **not** yet save more convoys than the rule: 27 vs 26 losses on 12 maps.
  Most losses happen when a worm hunts the convoy's *own* vibration, which no map of
  where worms will surface lets the convoy dodge. The next lever is the planner, not the
  model: for example, plan with risk predicted for the tick the convoy will reach each tile.
- What made the difference was the temporal and peak features. With raw per-tick readings only,
  ML lost to the rule (AUC 0.73 vs 0.86). Learning helps when the signal is noisy and depends
  on time.
- Cost: an ML prediction takes about 21 ms per tick, well within the 200 ms tick.
