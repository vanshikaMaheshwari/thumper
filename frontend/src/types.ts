// Mirrors the messages produced by backend/thumper/sim/world.py

export type Pos = [number, number];

export interface Site {
  name: string;
  x: number;
  y: number;
}

export interface Terrain {
  width: number;
  height: number;
  sandDepth: number[];
  spice: number[];
  rock: number[];
  blocked: number[];
  sietches: Site[];
  fields: Site[];
  reservoir: Site;
}

export interface ConvoyView {
  id: number;
  name: string;
  kind: "spice" | "water";
  target: string;
  x: number;
  y: number;
  status: "moving" | "harvesting" | "idle" | "lost";
  heading: "outbound" | "return";
  cargo: number;
  reroutes: number;
  path: Pos[];
}

export interface ThumperView {
  id: number;
  x: number;
  y: number;
  ttl: number;
}

export interface Sighting {
  x: number;
  y: number;
  tick: number;
}

export interface WormView {
  id: number;
  x: number;
  y: number;
  state: string;
  hunger: number;
}

export interface SimEvent {
  tick: number;
  kind: string;
  message: string;
}

export interface TickMsg {
  type: "tick";
  tick: number;
  risk: number[];
  convoys: ConvoyView[];
  thumpers: ThumperView[];
  sightings: Sighting[];
  worms: WormView[];
  events: SimEvent[];
  ledgerSize: number;
  flaggedCount: number;
  published: Fingerprint | null;
  towns: TownView[];
  spice: SpiceSummary;
  model: string; // e.g. "ml:HistGradientBoostingClassifier" or "baseline-rule"
  modelKey: "ml" | "rule";
  models: ("ml" | "rule")[];
  water: WaterSummary;
}

export interface TownView {
  name: string;
  x: number;
  y: number;
  need: number; // litres per day
  reserve: number; // litres in storage now
  storage: number; // storage capacity
  quota: number; // today's LP allocation
  delivered: number;
  coverage: number; // quota / need, 0..1
  reachable: boolean;
  routeRisk: number;
  spice: number;
  dry: boolean;
}

export interface WaterSummary {
  station: string;
  day: number;
  supply: number;
  need: number;
  stock: number;
  droughtFactor: number;
  fairWorstShare: number;
  firstComeWorstShare: number;
  firstCome: Record<string, number>;
}

export interface InitMsg extends Omit<TickMsg, "type"> {
  type: "init";
  seed: number;
  model: string;
  terrain: Terrain;
  paused?: boolean;
}

export interface StatusMsg {
  type: "status";
  paused: boolean;
}

export interface LedgerEntry {
  index: number;
  tick: number;
  kind: string;
  convoy: string;
  sender: string;
  receiver: string;
  loaded: number; // amount that set off
  amount: number; // amount delivered
  unit: string;
  prev_hash: string;
  hash: string;
}

export interface VerifyResult {
  ok: boolean;
  checked: number;
  tampered: number[];
  broken_links: number[];
  /** [first, last] ranges whose published fingerprint the chain no longer matches */
  rewritten: [number, number][];
  first_bad_index: number | null;
}

/** A ledger head hash published outside the server once a day (sent to every sietch). */
export interface Fingerprint {
  index: number; // the last record it covers
  hash: string;
  tick: number;
  day: number;
}


export interface AnomalyFlag {
  score: number;
  ratio: number; // delivered / loaded
  reason: string;
}

export interface SpiceAssignment {
  convoy: string;
  id: number;
  field: string;
  status: string;
  perDay: number; // expected kg delivered per day on this assignment
  loss: number | null; // chance of losing the convoy on one trip
}

export interface SpiceSummary {
  mode: "optimise" | "nearest";
  fields: { name: string; x: number; y: number; yield: number; risk: number }[];
  optimisedPerDay: number;
  nearestPerDay: number;
  pricedTick: number;
  assignments: SpiceAssignment[];
}
