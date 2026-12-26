# Thumper

**Dunesday hackathon, Track 2: Arrakis Pulse.** Spice convoys cross open sand where sandworms hunt by vibration.
Thumper predicts where worms will surface, routes convoys around the danger live, sends each
harvester to the spice field worth the most for its risk, shares
scarce water fairly between towns, even in a drought, and keeps a tamper-evident ledger of every spice and
water transfer.

What a judge can do in the demo (all controls sit in the strip above the map):

| Action | What happens |
|---|---|
| **Drop thumper**, then click open sand | A thumper starts pounding. Predicted risk blooms around it; convoys whose route crosses it reroute in the same tick. Worms are drawn to it as a decoy. |
| **Drought** | The wind-trap station's daily supply halves. A max-min fair LP resets every town's quota to the same share of need (first-come is shown for contrast); towns drain their stored water and tankers ration deliveries. Every delivery goes into the ledger. Towns whose every tanker route is too risky are cut off and their share goes to the rest. |
| **Sabotage a record** (or **Edit / Edit+rehash** on a ledger row) | Halves a past record's delivered amount without fixing its hash. **Verify ledger** names exactly which entry was edited, or where the chain breaks. |
| *(automatic)* | Every delivery records what was **loaded** and what was **delivered**. Now and then a crew skims cargo. An IsolationForest flags those records as **⚠ suspicious** and the event log says who did it. |
| **Pause / Resume** | Freezes the world mid-demo so you can explain what's on screen. Every open browser sees it. |
| **Risk heatmap** | Shows or hides the model's predicted worm risk. Worm surfacings appear as red pulsing rings either way. |
| *(automatic)* **Spice dispatch** | Five harvesters, five fields. Every 5 s an optimiser re-prices every convoy-field pairing (expected kg per tick, net of predicted worm risk) and re-plans the fleet. Drop a thumper next to a field and the convoy heading there switches to another one. |
| **God view** | Shows the true worm positions as pulsing rings (pink = hunting), which the predictor never sees. |

## 90-second demo script

**Before you present**

- Train the model once (`python -m thumper.predict.train`) so the header says
  `risk model: ml:...`. Without it the app runs on the rule-based model, which works but is
  a weaker story.
- Start the backend and frontend, open http://localhost:5180 full screen, press **Reset**.
  Leave **Risk heatmap** on and **God view** off.
- Let it run about 40 seconds before you start. By then there are ledger records, and
  usually one skim has already been flagged.
- If you lose your place, press **Pause**. Everything freezes so you can point and talk.

| Time | Do | Say | Point at |
|---|---|---|---|
| 0:00 | Nothing, just let it run. | "Arrakis: spice harvesters and water tankers cross open sand. Sandworms hunt by vibration, and nobody can see them coming." | Orange harvesters, blue tankers, the station in the middle, the four sietches in the corners. |
| 0:10 | Untick, then tick **Risk heatmap**. | "Red is where our model predicts a worm will surface in the next 3 seconds. It only sees noisy vibration sensors and past sightings, and it beats a hand-written rule by 2.3× on average precision." | The red patches; a red ring if a worm has just surfaced. |
| 0:22 | **Drop thumper**, then click open sand just ahead of a moving convoy. | "A thumper is a decoy: it pounds the sand. Risk spikes around it, and every convoy whose route crosses it reroutes on the same tick." | The rings, the convoy's dashed route bending away, "rerouted" in Events. |
| 0:32 | Tick **God view** for a few seconds, then untick. | "These are the real worms, hidden from the model. They're turning towards the thumper." | Pink rings moving towards the thumper. |
| 0:40 | Scroll to **Spice dispatch**. | "Each harvester goes to the field worth the most once you price in worm risk. That's an assignment problem, solved exactly. Over 12 maps it delivered 20% more spice than sending each convoy to its nearest field, and lost 58% fewer harvesters." | The "+N%" figure; a "switched to …" line in Events if one appears. |
| 0:52 | Press **Drought**. | "The wind-trap's output just halved. The LP reshares water so every town gets the same share of its need: 55% each. First-come would leave one town with nothing." | Water panel: equal quota bars, "55% vs 0%". |
| 1:05 | Scroll to **Ledger**. Tick **only flagged**. | "Every delivery records what was loaded and what arrived. A crew skimmed this load, and an IsolationForest flagged it. The record itself is perfectly valid." | The ⚠ suspicious row, loaded → delivered. |
| 1:15 | Press **Sabotage a record**, then **Verify ledger**. | "Now someone quietly edits an old record. Every record is hashed into the next one, so Verify names exactly which one was changed. Halving it usually gets the anomaly detector to flag it too." | "Ledger broken at record #N" under the map and in the Ledger panel. |
| 1:25 | Press **End drought**. | "Predict, route, share, audit: live, on one map." | |

**If something doesn't happen on cue**

- *No reroute when you drop the thumper:* the convoy's route didn't cross the danger.
  Drop another one right on its dashed line, or say "it was already clear of it" and move on.
- *No flagged record yet:* the detector needs 8 deliveries of one kind before it judges.
  Do the sabotage first, which gets flagged as well, then show the filter.
- *Spice panel shows no gain right now:* the nearest fields happen to be the safest at that
  moment. Quote the 12-map benchmark instead.

## Run it locally

You need **Python 3.11+** and **Node 20+** (22 LTS recommended, see `.nvmrc`).
Use two terminals.

**Terminal 1: backend** (FastAPI on port 8000)

Windows (PowerShell):

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn thumper.server:app --reload --port 8000
```

macOS / Linux:

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn thumper.server:app --reload --port 8000
```

**Terminal 2: frontend** (Vite on port 5180)

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5180. If port 8000 is taken, start the backend on another port
and point the frontend at it: `$env:THUMPER_BACKEND="http://127.0.0.1:8001"; npm run dev`
(PowerShell) or `THUMPER_BACKEND=http://127.0.0.1:8001 npm run dev` (macOS/Linux).

**Tests**

```powershell
cd backend
.\.venv\Scripts\python -m pytest -q
```

```bash
cd frontend
npm run typecheck
```

**Train the worm-risk model** (optional; the server uses the baseline rule until a model exists)

```powershell
cd backend
.\.venv\Scripts\python -m thumper.predict.train
```

This takes a few minutes (`--quick` for a ~30 s smoke run). It writes
`backend/models/worm_risk.joblib` and `backend/models/report.json`, the numbers for the "why ML"
slide. Restart the backend and the header shows `risk model: ml:...`. Set
`THUMPER_MODEL=baseline` to force the rule. To rerun only the convoy benchmark:
`.\.venv\Scripts\python -m thumper.predict.benchmark`. To check the spice optimiser against
the nearest-field dispatcher (about 6 minutes): `.\.venv\Scripts\python -m thumper.optimise.spice_benchmark`.

## Architecture

```mermaid
flowchart LR
  subgraph Browser["frontend/ (React + TS + Canvas)"]
    UI[App: map, events, water, ledger]
    Canvas[MapCanvas: terrain, risk heatmap, routes, convoys, thumpers]
  end

  subgraph API["backend/thumper/server.py (FastAPI)"]
    WS["/ws: tick stream, 5 Hz"]
    REST["/api/thumper, /api/drought, /api/water,<br/>/api/ledger, /api/ledger/verify,<br/>/api/ledger/sabotage, /api/pause,<br/>/api/resume, /api/reset"]
    Loop[tick loop]
  end

  subgraph Sim["sim/"]
    Terrain[terrain: Perlin sand, rock, spice]
    Worms[worms: HIDDEN hunger, sensitivity, territory]
    World[world: vibration field, thumpers, convoys]
  end

  Predict["predict/: noisy Observation -> risk grid<br/>baseline rule | scikit-learn model"]
  Path["pathing/: A* cost = dist + λ·risk + μ·own vibration<br/>replan on risk change"]
  Opt["optimise/: water max-min LP (HiGHS),<br/>spice assignment (Hungarian)"]
  Ledger["ledger/: SHA-256 hash chain + verify"]

  Loop --> World
  World --> Worms
  World --> Terrain
  World -- "noisy sensors only" --> Predict
  Predict -- risk grid --> Path
  Path -- routes --> World
  REST --> World
  REST --> Opt
  Opt --> Ledger
  World -- deliveries --> Ledger
  Loop --> WS --> UI --> Canvas
  UI --> REST
```

### Folder map

```
thumper/
├─ backend/
│  ├─ requirements.txt, pytest.ini
│  ├─ thumper/
│  │  ├─ config.py          every tunable number (λ, μ, noise, worm and convoy settings)
│  │  ├─ server.py          FastAPI app: WebSocket + REST
│  │  ├─ sim/               noise.py, terrain.py, worm.py, world.py
│  │  ├─ predict/           features.py (Observation), model.py, history.py, train.py, benchmark.py
│  │  ├─ pathing/           astar.py, planner.py
│  │  ├─ optimise/          water.py, spice.py, spice_benchmark.py
│  │  └─ ledger/            chain.py
│  ├─ tests/                A*, ledger, water, world, API
│  └─ models/               trained model + report (git-ignored)
└─ frontend/
   ├─ vite.config.ts        dev proxy /api and /ws to the backend
   └─ src/                  App.tsx, MapCanvas.tsx, LedgerPanel.tsx, WaterPanel.tsx, useSim.ts, api.ts, types.ts
```

### Message shapes

- `init` (on connect and after reset): terrain (flattened `width*height` arrays), sietches,
  spice fields, risk model name, plus everything in `tick`.
- `tick` (every 200 ms): `tick`, `risk[]`, `convoys[]` (position, remaining path, status,
  reroute count), `thumpers[]`, recent `sightings[]`, god-view `worms[]`, new `events[]`,
  `ledgerSize`.

The source of truth is `World.init_message()` / `World.tick_message()` in
`backend/thumper/sim/world.py` and `frontend/src/types.ts`.

## "Why ML if you wrote the rules?"

Have this answer ready for judges:

1. **The model never sees the rules' inputs.** Worms act on hidden variables (hunger,
   sensitivity threshold, territory, true position). The predictor only gets an
   `Observation`: noisy seismic readings, sand depth, spice and past sightings
   (`predict/features.py`). That's the real-world situation: you write the physics, but
   you can only *measure* part of it.
2. **It beats a baseline on worlds it never saw.** `BaselineRiskModel` is a hand-written
   rule. Trained on 3 worlds and tested on 2 new ones, the ML model has **2.26× the
   average precision** of the rule (0.196 vs 0.087). Among the 0.5% of tiles it flags as
   riskiest, 18.5% really see a worm, against 14% for the rule.
3. **Downstream, be honest:** on 12 more unseen worlds with the same A* planner, ML and
   the rule lose about the same number of convoys (27 vs 26). Better prediction hasn't
   turned into fewer losses yet, because most losses come from worms hunting the convoy's
   own vibration.
4. **Why learning was needed:** with only raw per-tick readings, ML *lost* to the rule
   (AUC 0.73 vs 0.86). It won once it got temporal features (5/20-tick averages, trend, how
   long a spot has been loud, local peak, time since a worm last fed nearby), because worms
   respond to sustained vibration and hidden hunger.

Full numbers, setup and caveats: [docs/ml-results.md](docs/ml-results.md).

## Spice dispatch: yield vs worm risk

Each harvester-field pairing is priced as expected spice per tick:

    cargo × P(survive the trip) / (trip time + P(lost) × time to relaunch)

P(survive) comes from the predicted risk along the cheapest route and at the field. The
fleet plan is a linear assignment problem: one field per convoy, at most 2 per field, with
a second convoy at the same field discounted 30% (shared route, double the vibration).
SciPy's Hungarian solver (`linear_sum_assignment`) gives the exact best plan. Convoys already
heading out switch only when the fleet gains 10% or more, so they don't dither.

All fields are priced at once with one compiled Dijkstra per field (SciPy `csgraph`, about 2 ms
for all five) rather than an A* per pair, so pricing fits inside a 200 ms tick.

| 12 maps × 1,500 ticks (rule risk model) | Nearest field (naive) | Optimiser |
|---|---|---|
| Spice delivered | 64,222 kg | **76,805 kg (+19.6%)** |
| Harvesters lost | 391 | **163 (−58%)** |
| Maps where it delivered more | | **11 of 12** |

Much of the gain comes from spreading convoys out. The naive dispatcher sends convoys that
share a home to the same field along the same route, where they get swallowed together.

## Two kinds of ledger security

| Threat | Caught by | How |
|---|---|---|
| Someone **edits** a record after it was written | Hash chain (`ledger/chain.py`) | Every record's SHA-256 covers its contents and the previous hash. **Verify** names the edited record, or where the chain breaks. |
| A crew **skims** cargo and writes an honest-looking record | Anomaly detector (`ledger/anomaly.py`) | IsolationForest per cargo kind on (loaded, delivered, delivered/loaded). It flags records that are outliers **and** are missing more than 5%. |

Why an IsolationForest and not just a fixed threshold? Normal road losses aren't known in
advance and differ by cargo, so the detector learns what "normal" looks like from the ledger
itself. Over 30 simulated ledgers it flagged 88% of skims with no false alarms. It needs 8
records of a cargo kind before it judges anything. It runs in a background thread (about
0.3 s), so the map never stutters.

## Build split (team of 2)

Hackathon: **Dunesday (IGDTUW), Track 2: Arrakis Pulse.** The track asks for a desert
survival and resource-intelligence system that optimises spice extraction, predicts sandworm
activity, manages water reserves, and detects suspicious transactions.

- **Round 2 deadline: 31 Dec 2026, 11:59 PM IST.** Submit a working prototype, a source code /
  repo link, a short explanation of the approach and technologies, and a **5–6 slide PPT**
  (not counting title and thank-you slides). The PPT covers: problem, solution and key features,
  tech stack, challenges faced, future scope and scalability, and business model / adoption.
- **Finale: 11 Jan 2027, 10 AM–5 PM, in person**, for shortlisted teams only: a live demo plus
  questions from the jury.
- **Judging:** innovation 20%, technical implementation 25%, problem-solving 25%, UX 15%,
  presentation 15%.

Only Person A builds (with Claude); Person B owns the submission material and testing.

| Dates | Person A: build | Person B: submission, testing |
|---|---|---|
| 26 Dec | Done: map, convoys, A*, thumper reroute, ML risk model, water LP, ledger verify. | Read the detailed track statement (organisers' "Tracks & Guidelines" doc) and list anything it asks for that is missing. |
| 27–28 Dec | **Suspicious transactions:** anomaly detection (IsolationForest) on ledger entries, e.g. a convoy "delivering" more than its field can yield. **Spice extraction:** choose which field each convoy works, trading yield against predicted risk. | Draft the 5–6 slides; take screenshots; write the approach explanation. |
| 29 Dec | UX polish: legend, hover tooltips, an ML vs rule toggle. Push the repo to GitHub. | Test everything by hand on a second laptop from a clean clone; log bugs. |
| 30 Dec | Bug fixes only. Record a 2-minute demo video as a backup. | Finalise the PPT and the explanation. |
| 31 Dec | **Submit by evening, well before 11:59 PM.** | Submit and check every link opens. |
| 1–10 Jan | If shortlisted: stronger planner (risk at arrival time, D* Lite), finale rehearsal. | Finale script, judge Q&A cheat sheet. |
| 11 Jan | Live demo. | Present. |

## Honest limitations

- Everything is simulated: terrain, worms and sensors are synthetic, tuned to be
  interesting, not to match any real system.
- The ML model beats the rule at prediction (2.26× average precision) but ties it on convoys lost.
- Replanning re-runs full A* on a 60×40 grid; D* Lite would be needed for much larger maps.
- The ledger catches edits to any entry except a rehashed edit of the *newest* entry;
  publishing the head hash closes that gap (see `test_ledger.py`).
- One shared world per backend process; no auth, no persistence across restarts.
- The spice benchmark uses the rule risk model (the ML model makes it ~5× slower). With the ML
  model live, fields with a harvester working read as high risk, because harvesting is noisy and
  noise is what draws worms. That's true in this simulation, but it makes occupied fields look
  worse than empty ones.
