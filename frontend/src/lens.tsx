import { createContext, useContext } from "react";

/**
 * Two ways to read the same simulation.
 *
 * "real":    the real-world problem Thumper solves: getting relief supplies and water
 *            through disaster-prone ground, where heavy-vehicle vibration can set off
 *            landslides and sinkholes, and where aid can be diverted on the way.
 * "arrakis": the hackathon track's fictional world: sandworms, spice, sietches.
 *
 * The backend speaks Arrakis; this file translates what is shown on screen.
 */
export type Lens = "real" | "arrakis";

const REAL: [RegExp, string][] = [
  [/Wind-trap Station/g, "Water Plant"],
  [/wind-trap/gi, "water plant"],
  [/Sietch (\w+)/g, "$1 Village"],
  [/sietches/gi, "villages"],
  [/sietch/gi, "village"],
  [/Convoy (Amber|Basalt|Cinder|Dusk|Ebon|Flint)/g, "Truck $1"],
  [/harvesters/g, "supply trucks"],
  [/Harvesters/g, "Supply trucks"],
  [/harvester/g, "supply truck"],
  [/Harvester/g, "Supply truck"],
  [/harvesting/g, "loading"],
  [/spice fields/g, "supply depots"],
  [/spice field/g, "supply depot"],
  [/Spice field/g, "Supply depot"],
  [/kg spice/g, "kg supplies"],
  [/Spice dispatch/g, "Supply dispatch"],
  [/\bspice\b/g, "supplies"],
  [/\bSpice\b/g, "Supplies"],
  [/Rock \(worms can't reach it\)/g, "Bedrock (stable)"],
  [/Rock \(safe from worms\)/g, "Bedrock (stable)"],
  [/Mountain \(impassable\)/g, "Impassable terrain"],
  [/out on the sand/g, "on the road"],
  [/Predicted worm risk/g, "Predicted collapse risk"],
  [/Worm surfaced at/g, "Ground collapsed at"],
  [/Worm surfaced/g, "Ground collapse"],
  [/was swallowed with/g, "was lost in a ground collapse with"],
  [/swallowed: the decoy worked/g, "set off the collapse safely, away from traffic"],
  [/predicted worm risk/gi, "predicted collapse risk"],
  [/worm risk/gi, "collapse risk"],
  [/real worms/g, "real unstable spots"],
  [/sandworms/gi, "ground collapses"],
  [/worms/g, "collapses"],
  [/worm/g, "collapse"],
  // A thumper is a vibration source that draws worms. Its real-world reading is a hazard
  // alert: sensors report strong shaking at a spot (an aftershock, a slope starting to move),
  // so risk rises there and the ground often gives way. Not a "controlled blast": nobody
  // sets off an unstable hillside next to a relief road.
  [/Thumper #(\d+) swallowed: the decoy worked/g, "Hazard alert #$1: the ground gave way there, with no truck on it"],
  [/Thumper #(\d+) pounding at/g, "Hazard alert #$1 raised at"],
  [/Thumper #(\d+) dropped at/g, "Hazard alert #$1 raised at"],
  [/Thumper #(\d+) went quiet/g, "Hazard alert #$1 cleared: the shaking stopped"],
  [/Thumper #(\d+)/g, "Hazard alert #$1"],
  [/Thumpers only work on/g, "Hazard alerts can only be raised on"],
  [/Drop thumper/g, "Hazard alert"],
  [/Thumper mode/g, "Alert mode"],
  [/drop a thumper/g, "raise a hazard alert"],
  [/Thumpers/g, "Hazard alerts"], // plural only: bare "Thumper" is the app's name
  [/a thumper/g, "a hazard alert"],
  [/thumpers/g, "hazard alerts"],
  [/thumper/g, "hazard alert"],
  [/a sand tile/g, "a tile of unstable ground"],
  [/Open sand/g, "Unstable ground"],
  [/open sand/g, "unstable ground"],
  [/Arrakis/g, "the region"],
];

export function translate(text: string, lens: Lens): string {
  if (lens === "arrakis" || !text) return text;
  return REAL.reduce((s, [re, to]) => s.replace(re, to), text);
}

export const LensContext = createContext<Lens>("real");

/** `const t = useT();  t("Sietch Kaal")` gives "Kaal Village" in the real-world view. */
export function useT(): (text: string) => string {
  const lens = useContext(LensContext);
  return (text: string) => translate(text, lens);
}

/** For labels that differ by more than words: `pick("God view", "Ground truth")`. */
export function usePick(): (arrakis: string, real: string) => string {
  const lens = useContext(LensContext);
  return (arrakis: string, real: string) => (lens === "real" ? real : arrakis);
}

export function useLens(): Lens {
  return useContext(LensContext);
}
