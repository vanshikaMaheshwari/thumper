"""Tunable constants for the whole simulation. Change numbers here, not in the modules."""

# World
WIDTH = 60
HEIGHT = 40
DEFAULT_SEED = 3
TICK_SECONDS = 0.2  # 5 ticks per second

# Vibration (what worms hear)
VIBRATION_PERSISTENCE = 0.5  # share of last tick's field that lingers
CONVOY_VIBRATION = 0.35  # a moving convoy
HARVEST_VIBRATION = 0.5  # a convoy harvesting spice is loud
THUMPER_VIBRATION = 1.6
THUMPER_TTL = 75  # ticks a thumper keeps pounding (15 s)
ROCK_DAMPING = 0.3  # rock carries vibration poorly

# Sensors: the predictor only ever sees noisy readings
SENSOR_NOISE_STD = 0.08
SIGHTING_MEMORY_TICKS = 300
SIGHTING_DECAY_TICKS = 100.0
SIGHTING_RADIUS = 4.0
QUIET_RADIUS = 12.0  # "time since a worm surfaced near here" looks this far

# Worms
WORM_COUNT = 4
WORM_SENSE_RADIUS = 12
WORM_KILL_RADIUS = 1.5
WORM_REST_TICKS = 30

# Pathing: cost = distance + LAMBDA * predicted_risk + MU * own_vibration
LAMBDA = 12.0
MU = 0.6
REPLAN_EVERY = 5  # ticks between routine replans
REPLAN_GAIN = 0.08  # switch routes only if the new one is at least 8% cheaper (ignores sensor noise)
RISK_SPIKE = 0.15  # immediate replan if risk on the route jumps by this much
REROUTE_COOLDOWN = 10  # ticks after a reroute during which flickering risk is ignored...
DANGER_RISK = 0.7  # ...unless a tile this risky lies within...
DANGER_LOOKAHEAD = 8  # ...the next this-many tiles of the route
MINOR_DETOUR_TILES = 2  # route changes this small are applied silently, not counted as reroutes

# Convoys
CONVOY_MOVE_EVERY = 2  # ticks per tile
HARVEST_TICKS = 15
RESPAWN_TICKS = 40

# Water network: a central wind-trap station, tankers, and towns that drink every tick
DAY_TICKS = 150  # one "day" = 30 s; the LP sets each town's quota for the day
TOWN_POPULATION = [1200, 800, 1500, 600]
LITRES_PER_PERSON_PER_DAY = 5.0
BASE_SUPPLY_FACTOR = 1.1  # on a normal day the station makes 110% of total need
TOWN_START_DAYS = 1.5  # towns start with a day and a half of water in storage...
TOWN_STORAGE_DAYS = 2.0  # ...and can hold at most two
TANKER_COUNT = 4
TANKER_CAPACITY = 7000.0  # litres per trip (fleet moves ~2x total need on a normal day)
TANKER_MIN_LOAD = 500.0  # never send a tanker out for less than this
ROUTE_RISK_CAP = 0.55  # a town is cut off if its safest tanker route is riskier than this
ROUTE_RISK_TOP_K = 5  # route risk = mean of the k riskiest tiles on the safest route
REACH_CHECK_EVERY = 10  # ticks between reachability checks

# Ledger: honest road losses, skimming crews, and the anomaly detector
ROAD_LOSS = (0.0, 0.03)  # honest deliveries lose 0-3% (spillage, evaporation)
SKIM_PROBABILITY = 0.12  # chance a delivery's crew skims cargo
SKIM_KEEPS = (0.6, 0.85)  # a skimmed delivery arrives with only 60-85% of its load
ANOMALY_MIN_RECORDS = 8  # per cargo kind, before the detector runs
ANOMALY_CONTAMINATION = 0.25  # IsolationForest's expected share of outliers
ANOMALY_MAX_RATIO = 0.95  # only records missing more than 5% can be flagged
AUDIT_EVERY = 25  # the live server re-runs the detector at most every 25 ticks (5 s)

# Spice: fields, harvesters, and the assignment optimiser
FIELD_COUNT = 5  # spice fields on the map (4-6)
SPICE_CONVOY_COUNT = 5  # harvesters (up to 6)
FIELD_CAPACITY = 2  # harvesters working one field at once (more = more vibration in one spot)
FIELD_CROWDING = 0.3  # a 2nd harvester at the same field is worth 30% less (shared route, double vibration)
SPICE_ASSIGNMENT = "optimise"  # "optimise" (yield vs worm risk) or "nearest" (naive baseline)
ASSIGN_EVERY = 25  # ticks between re-pricing every convoy-field pairing
ASSIGN_GAIN = 0.10  # switch convoys already on the way only if the fleet gains 10%+
ASSIGN_HAZARD = 1.0  # how strongly predicted risk turns into expected losses

# Planning with the risk at ARRIVAL time, not the risk now
ARRIVAL_PLANNING = True  # False = price every tile with the current prediction (old planner)
ARRIVAL_TAU_TICKS = 15.0  # the prediction horizon: trust "risk now" this long, then fade it

# Replanning a moving convoy: "dstar_lite" repairs each convoy's last search when risk changes
# (pathing/dstar_lite.py); "astar" re-runs A* from scratch every time (the old planner).
REPLANNER = "dstar_lite"
DSTAR_EPS = 0.25  # ignore tile-cost changes this small (about 2% risk): sensor noise isn't worth a repair
SLOW_RISK_TICKS = 150  # the "usual risk" of a tile is a moving average over about a day
