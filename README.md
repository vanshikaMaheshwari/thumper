# Thumper

**Hazard-aware relief logistics: get supplies and water through disaster zones safely,
fairly and without theft.**

Built for the Dunesday hackathon, Track 2 (Arrakis Pulse). The app opens in a
**Real world** view. One click on **Arrakis** shows the same simulation in the track's
fictional world.

## The real problem

After landslides, floods and earthquakes, and in long droughts, relief has to move by road
through dangerous ground, with too little water to go round. Four things go wrong, and
Thumper tackles each one:

| What goes wrong | What Thumper does | How |
|---|---|---|
| **Trucks drive into hazards.** Unstable slopes and sinkholes give way, and heavy-vehicle vibration can help set them off (as in Joshimath's subsidence and the Wayanad landslides). | **Predicts** where ground will fail next from cheap, noisy vibration sensors, and **reroutes** trucks around the danger the moment it appears. | ML model (gradient boosting on temporal sensor features) + risk-aware A*, repaired live with D* Lite |
| **Trucks go to the wrong place.** The nearest depot isn't always the best when the road there is dangerous. | Sends each truck to the depot worth the most **after pricing in road risk**. | Assignment optimisation (Hungarian algorithm) |
| **Water is shared unfairly.** In a shortage, first-come, first-served leaves some villages with nothing (as in drought-hit cities that run on tankers). | **Rations water fairly**: every village gets the same share of its need, and villages whose roads are cut off are planned around. | Max-min fair linear programme |
| **Aid disappears on the way.** Tankers deliver less than they were loaded with ("tanker mafia"), and records get edited afterwards. | Flags **suspicious deliveries** automatically and **proves** whether any record was altered. | IsolationForest anomaly detection + SHA-256 hash-chained ledger |

**Why a simulation?** Real hazard and theft data is scarce and sensitive, so Thumper runs on
a simulated region: hidden "true" hazards, noisy sensors, trucks, tankers and villages. The
model only ever sees the sensors, exactly as it would in the field. Who could use it:
disaster-management authorities and relief NGOs planning convoys, water boards running
drought tanker programmes, and mining or hill-road operators managing unstable ground.

**How the two views line up**

| Real world | Arrakis (track theme) |
|---|---|
| Ground collapse (landslide, sinkhole) | Sandworm surfacing |
| Hazard alert (sensors report strong ground shaking at a spot: an aftershock, a slope starting to move) | Thumper (vibration source that draws worms) |
| Supply truck, supply depot | Spice harvester, spice field |
| Village, water plant | Sietch, wind-trap station |
| Aid diversion | Cargo skimming |

<!-- Add links here once you have them:
**Live demo:** https://...  ·  **2-minute video:** https://...
-->

What a judge can do in the demo (all controls sit in the strip above the map; names below are the Arrakis ones):

| Action | What happens |
|---|---|
| **▶ Guided demo** | Runs the whole story by itself in about a minute, with a caption at each step: ML vs rule, a thumper in front of a convoy, the real worms, spice dispatch, a drought, sabotage and verify. Press again to stop. |
| **Risk model: ML / Rule** | Switches the risk predictor live between the trained model and the hand-written rule. The heatmap, routes and spice plan all follow. |
| *Hover the map* | Says what anything is: a convoy's job and load, a town's water, a field's yield and risk, or the risk on a tile. A legend under the map lists every mark. |
| **Drop thumper**, then click open sand | A thumper starts pounding. Predicted risk blooms around it; convoys whose route crosses it reroute in the same tick. Worms are drawn to it as a decoy. |
| **Drought** | The wind-trap station's daily supply halves. A max-min fair LP resets every town's quota to the same share of need (first-come is shown for contrast); towns drain their stored water and tankers ration deliveries. Every delivery goes into the ledger. Towns whose every tanker route is too risky are cut off and their share goes to the rest. |
| **Sabotage a record** (or **Edit / Edit+rehash** on a ledger row) | Halves a past record's delivered amount without fixing its hash. **Verify ledger** puts a big banner over the map naming exactly which entry was edited, and the row turns red in the ledger. |
| **Rewrite** on a ledger row | The insider attack: halves the amount **and recomputes every hash after it**, so the chain checks out internally. Verify still catches it, because the chain no longer matches the **published fingerprint**: the head hash sent to every sietch at the end of each day (shown above the ledger table). |
| *(automatic)* | Every delivery records what was **loaded** and what was **delivered**. Now and then a crew skims cargo. An IsolationForest flags those records as **⚠ suspicious** and the event log says who did it. |
| **Pause / Resume** | Freezes the world mid-demo so you can explain what's on screen. Every open browser sees it. |
| **Risk heatmap** | Shows or hides the predicted worm risk, in magenta over dimmed sand. Worm surfacings appear as red pulsing rings either way. |
| *(automatic)* **Spice dispatch** | Five harvesters, five fields. Every 5 s an optimiser re-prices every convoy-field pairing (expected kg per tick, net of predicted worm risk) and re-plans the fleet. Drop a thumper next to a field and the convoy heading there switches to another one. |
| **God view** | Shows the true worm positions as pulsing rings (pink = hunting), which the predictor never sees. |

## 90-second demo script

**Before you present**

- The trained model ships in the repo (`backend/models/`), so the header says
  `risk model: trained ML` straight after a fresh clone.
- Short on nerve or time? **▶ Guided demo** runs the same story by itself, with captions.
- Start the backend and frontend, open http://localhost:5180 full screen, press **Reset**.
  Leave **Risk heatmap** on and **Ground truth** off.
- Let it run about 40 seconds before you start. By then there are ledger records, and
  usually one skim has already been flagged.
- If you lose your place, press **Pause**. Everything freezes so you can point and talk.

The app opens in the **Real world** view, and the script uses its words. End by clicking
**Arrakis** to show it also answers the hackathon track as written.

| Time | Do | Say | Point at |
|---|---|---|---|
| 0:00 | Nothing, just let it run. | "After a landslide or flood, relief trucks and water tankers have to cross unstable ground. Heavy vehicles can set it off, and nobody can see where it will give way next." | Orange supply trucks, blue tankers, the water plant in the middle, the four villages in the corners. |
| 0:10 | Click **Rule**, then **ML** in the risk-model switch. | "Magenta is where we predict the ground will collapse next, from cheap noisy vibration sensors. That was a hand-written rule; this is our trained model. It beats the rule 2.3× on average precision." | The magenta patches changing shape. |
| 0:22 | **Hazard alert**, then click unstable ground on a moving truck's dashed route, well ahead of it. | "A sensor reports strong ground shaking here, say an aftershock. Risk spikes, and every truck whose road crosses it reroutes instantly." | The rings, the truck's dashed route bending away, "rerouted" in Events. |
| 0:32 | Tick **Ground truth** for a few seconds, then untick. | "This is where the ground is really failing. The model never sees it; it only has the sensors." | Pink rings. |
| 0:40 | Scroll to **Supply dispatch**. | "Each truck goes to the depot worth the most once road risk is priced in, an assignment problem solved exactly. Over 12 maps that delivered 20% more supplies than 'nearest depot', with 58% fewer trucks lost." | The "+N%" figure; a "switched to …" line in Events if one appears. |
| 0:52 | Press **Drought**. | "The water plant's output just halved. Our optimiser rations it so every village gets the same share of its need: 55% each. First-come, first-served would leave one village with nothing." | Water panel: equal quota bars, "55% vs 0%". |
| 1:05 | Scroll to **Ledger**. Tick **only flagged**. | "Every delivery records what was loaded and what arrived. This tanker arrived short, and our anomaly detector flagged it as possible diversion, even though the record itself is valid." | The ⚠ possible diversion row, loaded → delivered. |
| 1:15 | Press **Sabotage a record**, then **Verify ledger**. | "Now someone edits an old record to cover it up. Every record is hashed into the next, so Verify names exactly which one was changed. And even an insider who recomputes every hash is caught: each evening the ledger's fingerprint goes out by SMS to every village." | The red banner and the red ledger row; then the fingerprint box above the table (optionally **Rewrite** a row and Verify again). |
| 1:25 | Press **End drought**, then click **Arrakis**. | "Same engine, and it's also the hackathon's Arrakis: trucks are spice harvesters, collapses are sandworms. Predict the hazard, route around it, share water fairly, catch every diversion." | The labels changing. |

**If something doesn't happen on cue**

- *No reroute after a hazard alert:* the truck's route didn't cross the danger.
  Raise another one right on its dashed line, or say "it was already clear of it" and move on.
- *No flagged record yet:* the detector needs 8 deliveries of one kind before it judges.
  Do the sabotage first, which gets flagged as well, then show the filter.
- *Supply dispatch shows no gain right now:* the nearest depots happen to be the safest at that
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

**Retrain the worm-risk model** (optional: a trained model already ships in `backend/models/`)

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

## Deploy it (so judges don't have to install anything)

The backend and frontend deploy separately. Both have free tiers.

1. **Backend on Render.** Push this repo to GitHub, then on render.com choose
   **New → Blueprint** and pick the repo. `render.yaml` sets everything up. When it's live,
   copy its URL (like `https://thumper-api.onrender.com`).
2. **Frontend on Vercel.** On vercel.com choose **Add New → Project**, pick the repo, set
   **Root Directory** to `frontend`, and add an environment variable
   `VITE_BACKEND_URL` = the Render URL. Deploy.
3. **Connect them.** Back on Render, set `THUMPER_CORS_ORIGINS` to your Vercel URL (like
   `https://thumper.vercel.app`) and redeploy.

Notes: Render's free tier sleeps after about 15 minutes idle, and the first visit can take
about a minute to wake it, so open it once before judging. Everyone who opens the site
shares one live world.

## Architecture

```mermaid
flowchart LR
  subgraph Browser["frontend/ (React + TS + Canvas)"]
    UI[App: map, events, water, ledger]
    Canvas[MapCanvas: terrain, risk heatmap, routes, convoys, thumpers]
  end

  subgraph API["backend/thumper/server.py (FastAPI)"]
    WS["/ws: tick stream, 5 Hz"]
    REST["/api/thumper, /api/drought, /api/water,<br/>/api/ledger, /api/ledger/verify,<br/>/api/ledger/sabotage, /api/model,<br/>/api/pause, /api/resume, /api/reset"]
    Loop[tick loop]
  end

  subgraph Sim["sim/"]
    Terrain[terrain: Perlin sand, rock, spice]
    Worms[worms: HIDDEN hunger, sensitivity, territory]
    World[world: vibration field, thumpers, convoys]
  end

  Predict["predict/: noisy Observation -> risk grid<br/>baseline rule | scikit-learn model"]
  Path["pathing/: A* cost = dist + λ·risk + μ·own vibration<br/>D* Lite repairs routes on risk change"]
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
│  ├─ tests/                A*, D* Lite, ledger, water, world, API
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
3. **Downstream, be honest:** on 36 more unseen worlds, ML and the rule lose about the same
   number of convoys (310 vs 323, inside the noise: ML did better on 16 maps and worse on 16).
   Better prediction hasn't turned into fewer losses, because most losses come from worms
   hunting the convoy's own vibration.
4. **What the planner gained:** routes are priced with the risk expected when the convoy
   *arrives* at each tile: the forecast for near tiles, a tile's usual risk for far ones. That
   didn't change losses either, but it cut reroutes by 45–69%, so convoys stop zig-zagging.
5. **Why learning was needed:** with only raw per-tick readings, ML *lost* to the rule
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
| An **insider who runs the server** edits a record and recomputes every hash after it | Published fingerprint (`Ledger.publish`) | At the end of each day the head hash is copied outside the server (in the story: an SMS to every village). A rewritten chain can't match it, so **Verify** reports which day's records were rewritten. |
| A crew **skims** cargo and writes an honest-looking record | Anomaly detector (`ledger/anomaly.py`) | IsolationForest per cargo kind on (loaded, delivered, delivered/loaded). It flags records that are outliers **and** are missing more than 5%. |

Why an IsolationForest and not just a fixed threshold? Normal road losses aren't known in
advance and differ by cargo, so the detector learns what "normal" looks like from the ledger
itself. Over 30 simulated ledgers it flagged 88% of skims with no false alarms. It needs 8
records of a cargo kind before it judges anything. It runs in a background thread (about
0.3 s), so the map never stutters.

## Replanning with D* Lite

A moving convoy doesn't re-run A* from scratch when risk changes. Each convoy keeps a
**D* Lite** search (`pathing/dstar_lite.py`, Koenig & Likhachev 2002): it searches backwards
from the destination and, when risk changes or the convoy moves on, repairs only the part of
the search those changes touch. `config.REPLANNER = "astar"` switches back to plain A*.

- **Same answers as A\*:** tests check that D* Lite's route costs exactly what A*'s does, on
  random maps and after 15 rounds of moving and changing costs (`tests/test_dstar_lite.py`).
- **Where it shines:** when changes are local (a hazard flaring up near the convoy), 20
  repairs searched **421 tiles vs 40,963** for A* from scratch, about 12× faster.
- **On this simulation (12 maps × 1,200 ticks):**

| | A* from scratch | D* Lite |
|---|---|---|
| Time spent replanning | 219 s | 216 s |
| Reroutes | 249 | 211 (−15%) |
| Convoys lost | 168 | 178 |
| Deliveries | 1,184 | 1,178 |

The time is a tie because risk here changes everywhere, not just near the convoy. D* Lite's
advantage grows with map size and with how local the changes are (real sensor networks).
Tile costs for D* Lite blend risk-now and usual risk by straight-line distance from the
convoy (A* uses steps along the route), and changes under 2% risk are ignored as noise.

## Honest limitations

- Everything is simulated: terrain, worms and sensors are synthetic, tuned to be
  interesting, not to match any real system.
- The ML model beats the rule at prediction (2.26× average precision) but ties it on convoys lost
  (36 maps), with or without arrival-time planning.
- D* Lite is not faster than A* *on this map*: the risk field is noisy everywhere and
  arrival-time pricing shifts as a convoy moves, so ~80 tile costs change between replans
  and a repair costs about what a fresh A* does (see "Replanning with D* Lite"). It also
  lost slightly more convoys on 12 maps (178 vs 168), mostly within map-to-map noise.
- The published fingerprint only protects records up to the last publish (once a day,
  every 30 s in the demo). Records written since then can still be rewritten unnoticed
  until the next one. In the demo the fingerprint stays on the same server; in real use
  it must go somewhere the operator can't edit (SMS to villages, a public notice board).
- One shared world per backend process; no auth, no persistence across restarts.
- The spice benchmark uses the rule risk model (the ML model makes it ~5× slower). With the ML
  model live, fields with a harvester working read as high risk, because harvesting is noisy and
  noise is what draws worms. That's true in this simulation, but it makes occupied fields look
  worse than empty ones.
