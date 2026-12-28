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

## Downstream: convoy losses are a tie (36 maps)

Full simulation (5 harvesters, 4 tankers, spice optimiser, a random thumper every 40 ticks),
36 maps never used in training (seeds 21–56), 1,500 ticks each, the same thumper drops for
every setup. Two planners were tried with each model:

- **Risk now:** every tile on the route is priced with the current prediction.
- **Arrival-time:** a tile the convoy reaches after k steps is priced with
  w·(risk now) + (1−w)·(usual risk), where w = exp(−2k/15) fades over the model's 15-tick
  horizon, and "usual risk" is a slow moving average of past predictions. Near tiles use the
  forecast; far tiles use what that place is normally like, because by the time the convoy
  gets there the forecast is stale.

| Setup | Convoys lost | Deliveries | Spice (kg) | Reroutes |
|---|---|---|---|---|
| Rule, risk now | 323 | 2,977 | 253,056 | 3,899 |
| Rule, arrival-time | 341 | 2,984 | 254,134 | 1,196 |
| ML, risk now | 339 | 2,854 | 243,074 | 6,362 |
| **ML, arrival-time** (what the app runs) | **310** | 2,908 | 247,937 | 3,484 |

Paired by map, ML + arrival-time against the rule (risk now) loses fewer convoys on 16 maps
and more on 16, saving 0.36 convoys per map, ±1.47 at 95% confidence. **That is noise, not a
win.** None of the loss differences in the table is statistically meaningful.

What the arrival-time planner clearly does: it **cuts reroutes by 45% (ML) and 69% (rule)**
with no measurable cost in safety, and deliveries go up slightly for both. The app runs it
for that reason: steadier routes, same safety (`ARRIVAL_PLANNING` in `config.py`).

Earlier, smaller runs (3 harvesters, 12 maps) showed a similar tie (26 rule vs 27 ML).

## How to say it honestly

- At prediction, ML clearly wins on maps it never saw: 2.3× the average precision.
- Downstream it does **not** save more convoys than the rule: on 36 maps the gap is inside the
  noise, even with arrival-time planning. Most losses happen when a worm hunts the convoy's
  *own* vibration, which no map of where worms will surface lets the convoy dodge.
- Planning with arrival-time risk didn't change losses either, but it cut reroutes by about half,
  so routes are much steadier. We tested it, measured it, and kept it for that reason.
- What made the difference was the temporal and peak features. With raw per-tick readings only,
  ML lost to the rule (AUC 0.73 vs 0.86). Learning helps when the signal is noisy and depends
  on time.
- Cost: an ML prediction takes about 21 ms per tick, well within the 200 ms tick.
