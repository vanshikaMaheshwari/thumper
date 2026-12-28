import { useRef, useState } from "react";
import { api } from "./api";
import { type Lens, translate } from "./lens";
import type { Terrain, TickMsg } from "./types";

/** What the guided demo needs from the app: the latest frame, and the switches it flips. */
export interface DemoHooks {
  frame: () => TickMsg | null;
  terrain: Terrain;
  setShowRisk: (v: boolean) => void;
  setShowWorms: (v: boolean) => void;
  verify: () => Promise<void>;
  onSabotaged: () => void;
  lens: Lens;
}

const pct = (v: number) => `${Math.round(v * 100)}%`;

/** Find open sand just ahead of a moving convoy, so the thumper lands where it matters. */
function spotAheadOfConvoy(frame: TickMsg, terrain: Terrain): { x: number; y: number; convoy: string } | null {
  const sand = (x: number, y: number) =>
    x >= 0 && y >= 0 && x < terrain.width && y < terrain.height && !terrain.rock[y * terrain.width + x] && !terrain.blocked[y * terrain.width + x];
  const moving = frame.convoys
    .filter((c) => c.status === "moving" && c.path.length > 14)
    .sort((a, b) => (a.kind === "spice" ? -1 : 1) - (b.kind === "spice" ? -1 : 1));
  // Far enough ahead that worms drawn to the decoy surface away from every convoy, not under one.
  const clear = (x: number, y: number) =>
    frame.convoys.every((c) => c.status === "idle" || Math.max(Math.abs(c.x - x), Math.abs(c.y - y)) >= 7);
  for (const c of moving) {
    for (const [px, py] of c.path.slice(9, 22)) {
      for (const [dx, dy] of [[0, 0], [1, 0], [0, 1], [-1, 0], [0, -1]]) {
        if (sand(px + dx, py + dy) && clear(px + dx, py + dy)) return { x: px + dx, y: py + dy, convoy: c.name };
      }
    }
  }
  return null;
}

/** One click runs the whole story with a caption at each step, about a minute long. */
export function useGuidedDemo(h: DemoHooks) {
  const [caption, setCaption] = useState("");
  const [running, setRunning] = useState(false);
  const stopped = useRef(false);

  const wait = (ms: number) =>
    new Promise<void>((resolve, reject) => {
      const t0 = Date.now();
      const id = setInterval(() => {
        if (stopped.current) {
          clearInterval(id);
          reject(new Error("stopped"));
        } else if (Date.now() - t0 >= ms) {
          clearInterval(id);
          resolve();
        }
      }, 100);
    });

  /** Caption for the current view: [Arrakis wording, real-world wording]. */
  const say = async (text: string | [string, string], ms: number) => {
    setCaption(Array.isArray(text) ? (h.lens === "real" ? text[1] : text[0]) : translate(text, h.lens));
    await wait(ms);
  };

  const run = async () => {
    stopped.current = false;
    setRunning(true);
    let usedModel: "ml" | "rule" | null = null;
    try {
      await api.resume();
      h.setShowWorms(false);
      h.setShowRisk(true);
      await say(
        [
          "Arrakis. Harvesters (orange) and water tankers (blue) cross open sand, where sandworms hunt by vibration.",
          "A disaster zone. Supply trucks (orange) and water tankers (blue) cross unstable ground, where heavy-vehicle vibration can set off landslides and sinkholes.",
        ],
        7000,
      );

      const f = h.frame();
      if (f && f.models.includes("ml")) {
        usedModel = f.modelKey;
        await api.setModel("rule");
        await say(
          [
            "Magenta is predicted worm risk for the next 3 seconds. This is a hand-written rule…",
            "Magenta is predicted ground-collapse risk for the next few minutes, from cheap vibration sensors. This is a hand-written rule…",
          ],
          5500,
        );
        await api.setModel("ml");
        await say("…and this is the trained model. It only sees noisy sensors, and it beats the rule 2.3× at average precision.", 6500);
      } else {
        await say("Magenta is predicted worm risk for the next 3 seconds, from noisy vibration sensors only.", 6000);
      }

      const frame = h.frame();
      const spot = frame && spotAheadOfConvoy(frame, h.terrain);
      if (spot) {
        await api.dropThumper(spot.x, spot.y);
        await say([
            `A thumper dropped on ${spot.convoy}'s route, well ahead of it. Risk spikes around it, and the convoy reroutes on the same tick.`,
            `A controlled blast on ${translate(spot.convoy, "real")}'s road ahead: crews set off unstable ground on purpose, away from traffic. Risk spikes there, and the truck reroutes instantly.`,
          ], 7000);
      }

      h.setShowWorms(true);
      await say(
        [
          "God view: the real worms, which the model never sees, turn towards the thumper. It's a decoy.",
          "Ground truth: where the ground is really failing. The model never sees this; it only has the sensors.",
        ],
        6000,
      );
      h.setShowWorms(false);

      const s = h.frame()?.spice;
      if (s) {
        const gain = s.nearestPerDay > 0 ? s.optimisedPerDay / s.nearestPerDay - 1 : 0;
        await say(
          [
            `Each harvester goes to the field worth the most after worm risk. Right now that's ${gain > 0.005 ? `+${pct(gain)}` : "level"} vs the nearest field. Over 12 maps: 20% more spice, 58% fewer losses.`,
            `Each truck is sent to the depot worth the most once road risk is priced in. Right now that's ${gain > 0.005 ? `+${pct(gain)}` : "level"} vs the nearest depot. Over 12 maps: 20% more supplies delivered, 58% fewer trucks lost.`,
          ],
          7500,
        );
      }

      await api.drought(0.5);
      await say(["Drought: the wind-trap's water output just halved…", "Drought: the water plant's output just halved…"], 2500);
      const w = h.frame()?.water;
      await say(
        w
          ? [
              `…and the LP reshares it fairly: every town gets ${pct(w.fairWorstShare)} of its need. First-come would leave one town with ${pct(w.firstComeWorstShare)}.`,
              `…and an optimiser rations it fairly: every village gets ${pct(w.fairWorstShare)} of its need. First-come, first-served would leave one village with ${pct(w.firstComeWorstShare)}.`,
            ]
          : "…and the LP reshares it so every town gets the same share of its need.",
        7500,
      );

      const { entries } = await api.ledger();
      if (entries.length > 2) {
        const e = entries[Math.floor(entries.length / 2)];
        await api.sabotage(e.index, Math.round(e.amount * 0.5));
        h.onSabotaged();
        await say([
            `Someone quietly edits ledger record #${e.index}: ${e.amount} ${e.unit} becomes ${Math.round(e.amount * 0.5)}. Is anyone going to notice?`,
            `Someone quietly edits delivery record #${e.index}: ${e.amount} ${e.unit} becomes ${Math.round(e.amount * 0.5)}, to hide diverted aid. Will anyone notice?`,
          ], 5000);
        await h.verify();
        await say("Every record's hash covers the one before it, so Verify names exactly which record was changed.", 7000);
      }

      await api.drought(1);
      await say(
        [
          "Predict the worm. Route around it. Save every drop.",
          "Predict the hazard. Route around it. Share every drop fairly. Catch every diversion.",
        ],
        5500,
      );
    } catch (e) {
      if ((e as Error).message !== "stopped") setCaption((e as Error).message);
    } finally {
      if (usedModel === "rule") await api.setModel("rule").catch(() => {});
      setRunning(false);
      if (!stopped.current) setTimeout(() => setCaption(""), 4000);
      else setCaption("");
    }
  };

  const stop = () => {
    stopped.current = true;
  };

  return { caption, running, run, stop };
}
