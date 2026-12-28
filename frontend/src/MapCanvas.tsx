import { useEffect, useMemo, useRef, useState } from "react";
import { useT } from "./lens";
import type { Terrain, TickMsg } from "./types";

export const TILE = 14;
export const KIND_COLOURS = { spice: "#f0a040", water: "#5fa8c9" } as const;

interface Props {
  terrain: Terrain;
  frame: TickMsg;
  showRisk: boolean;
  showWorms: boolean;
  thumperMode: boolean;
  onTileClick: (x: number, y: number) => void;
}

function mix(a: [number, number, number], b: [number, number, number], t: number): string {
  const c = a.map((v, i) => Math.round(v + (b[i] - v) * t));
  return `rgb(${c[0]},${c[1]},${c[2]})`;
}

/** Paint static terrain once into an offscreen canvas. */
function paintTerrain(t: Terrain): HTMLCanvasElement {
  const canvas = document.createElement("canvas");
  canvas.width = t.width * TILE;
  canvas.height = t.height * TILE;
  const ctx = canvas.getContext("2d")!;
  for (let y = 0; y < t.height; y++) {
    for (let x = 0; x < t.width; x++) {
      const i = y * t.width + x;
      if (t.blocked[i]) ctx.fillStyle = "#2a201b";
      else if (t.rock[i]) ctx.fillStyle = "#6e5c4d";
      else ctx.fillStyle = mix([238, 207, 150], [196, 128, 64], t.sandDepth[i]);
      ctx.fillRect(x * TILE, y * TILE, TILE, TILE);
      if (t.spice[i] > 0.05) {
        ctx.fillStyle = `rgba(214, 84, 24, ${0.45 * t.spice[i]})`;
        ctx.fillRect(x * TILE, y * TILE, TILE, TILE);
      }
    }
  }
  return canvas;
}

/** Two rings expanding from (x, y) and fading, cycling every 10 ticks. */
function pulseRings(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  tick: number,
  rgb: string,
  from: number,
  to: number,
  alpha: number,
) {
  for (let ring = 0; ring < 2; ring++) {
    const phase = ((tick + ring * 5) % 10) / 10;
    ctx.strokeStyle = `rgba(${rgb}, ${alpha * (1 - phase)})`;
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.arc(x, y, from + phase * (to - from), 0, Math.PI * 2);
    ctx.stroke();
  }
}

export function MapCanvas({ terrain, frame, showRisk, showWorms, thumperMode, onTileClick }: Props) {
  const ref = useRef<HTMLCanvasElement>(null);
  const [hover, setHover] = useState<{ left: number; top: number; text: string } | null>(null);
  const t = useT();
  const base = useMemo(() => paintTerrain(terrain), [terrain]);
  const W = terrain.width * TILE;
  const H = terrain.height * TILE;

  useEffect(() => {
    const ctx = ref.current?.getContext("2d");
    if (!ctx) return;
    ctx.clearRect(0, 0, W, H);
    ctx.drawImage(base, 0, 0);
    const c = (v: number) => v * TILE + TILE / 2;

    if (showRisk) {
      // Dim the sand so the prediction stands out, then paint risk in magenta (never a sand colour).
      ctx.fillStyle = "rgba(25, 12, 30, 0.35)";
      ctx.fillRect(0, 0, W, H);
      for (let i = 0; i < frame.risk.length; i++) {
        const r = frame.risk[i];
        if (r < 0.06) continue;
        ctx.fillStyle = `rgba(255, 30, 160, ${Math.min(0.85, 0.15 + r * 0.75)})`;
        ctx.fillRect((i % terrain.width) * TILE, Math.floor(i / terrain.width) * TILE, TILE, TILE);
      }
    }

    // Towns: the blue fill shows how full their water storage is; red outline = dry or cut off
    for (const t of frame.towns) {
      const size = TILE + 12;
      const left = t.x * TILE - 6;
      const top = t.y * TILE - 6;
      const level = Math.max(0, Math.min(1, t.reserve / t.storage));
      ctx.fillStyle = "#2a1f18";
      ctx.fillRect(left, top, size, size);
      ctx.fillStyle = "#5fa8c9";
      ctx.fillRect(left, top + size * (1 - level), size, size * level);
      ctx.strokeStyle = t.dry || !t.reachable ? "#ff5a5a" : "#0b1a26";
      ctx.lineWidth = t.dry || !t.reachable ? 3 : 2;
      ctx.strokeRect(left, top, size, size);
    }

    // Wind-trap station (water source)
    const st = terrain.reservoir;
    ctx.fillStyle = "#5fa8c9";
    ctx.strokeStyle = "#0b1a26";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.arc(c(st.x), c(st.y), 11, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = "#0b1a26";
    ctx.beginPath();
    ctx.arc(c(st.x), c(st.y), 4, 0, Math.PI * 2);
    ctx.fill();
    for (const f of terrain.fields) {
      ctx.save();
      ctx.translate(c(f.x), c(f.y));
      ctx.rotate(Math.PI / 4);
      ctx.fillStyle = "#e0581a";
      ctx.strokeStyle = "#2a1205";
      ctx.lineWidth = 2;
      ctx.fillRect(-8, -8, 16, 16);
      ctx.strokeRect(-8, -8, 16, 16);
      ctx.restore();
    }

    // Convoy routes
    frame.convoys.forEach((cv) => {
      if (cv.path.length < 2) return;
      ctx.strokeStyle = KIND_COLOURS[cv.kind];
      ctx.lineWidth = 2.5;
      ctx.setLineDash([6, 4]);
      ctx.beginPath();
      cv.path.forEach(([x, y], j) => (j ? ctx.lineTo(c(x), c(y)) : ctx.moveTo(c(x), c(y))));
      ctx.stroke();
      ctx.setLineDash([]);
    });

    // Thumpers: pulsing rings
    for (const t of frame.thumpers) {
      for (let ring = 0; ring < 3; ring++) {
        const phase = ((frame.tick + ring * 4) % 12) / 12;
        ctx.strokeStyle = `rgba(255, 240, 200, ${1 - phase})`;
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(c(t.x), c(t.y), 4 + phase * 40, 0, Math.PI * 2);
        ctx.stroke();
      }
      ctx.fillStyle = "#fff4d6";
      ctx.strokeStyle = "#1a1a1a";
      ctx.beginPath();
      ctx.arc(c(t.x), c(t.y), 5, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    }

    // Worm surfacings: a dark crater with red rings that pulse outward, fading over 60 ticks
    for (const s of frame.sightings) {
      const fade = Math.max(0, 1 - (frame.tick - s.tick) / 60);
      if (fade <= 0) continue;
      ctx.fillStyle = `rgba(60, 0, 10, ${0.8 * fade})`;
      ctx.beginPath();
      ctx.arc(c(s.x), c(s.y), 9, 0, Math.PI * 2);
      ctx.fill();
      pulseRings(ctx, c(s.x), c(s.y), frame.tick, "255, 60, 80", 9, 26, fade);
    }

    // God view: the hidden true worms, as smaller pulsing rings (pink = hunting)
    if (showWorms) {
      for (const w of frame.worms) {
        const colour = w.state === "hunting" ? "255, 45, 111" : "170, 90, 230";
        pulseRings(ctx, c(w.x), c(w.y), frame.tick, colour, 3, 16, 1);
        ctx.fillStyle = `rgb(${colour})`;
        ctx.beginPath();
        ctx.arc(c(w.x), c(w.y), 3, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    // Convoys (idle tankers wait inside the station and aren't drawn)
    frame.convoys.forEach((cv) => {
      if (cv.status === "idle") return;
      ctx.fillStyle = cv.status === "lost" ? "#555" : KIND_COLOURS[cv.kind];
      ctx.strokeStyle = "#111";
      ctx.lineWidth = 2;
      ctx.fillRect(cv.x * TILE - 3, cv.y * TILE - 3, TILE + 6, TILE + 6);
      ctx.strokeRect(cv.x * TILE - 3, cv.y * TILE - 3, TILE + 6, TILE + 6);
      if (cv.status === "harvesting") {
        ctx.strokeStyle = "#e0581a";
        ctx.strokeRect(cv.x * TILE - 6, cv.y * TILE - 6, TILE + 12, TILE + 12);
      }
    });
  }, [base, frame, showRisk, showWorms, terrain, W, H]);

  /** What's under the cursor, in words (convoys first: they're what people point at). */
  const describe = (x: number, y: number): string | null => {
    const near = (px: number, py: number, r: number) => Math.abs(px - x) <= r && Math.abs(py - y) <= r;
    const cv = frame.convoys.find((c) => c.status !== "idle" && near(c.x, c.y, 1));
    if (cv) {
      const where =
        cv.status === "moving" ? (cv.heading === "outbound" ? `heading to ${cv.target}` : "heading home") : cv.status;
      const load = cv.cargo > 0 ? ` · carrying ${cv.cargo} ${cv.kind === "spice" ? "kg spice" : "L water"}` : "";
      return `${cv.name}: ${where}${load} · rerouted ${cv.reroutes}×`;
    }
    const town = frame.towns.find((t) => near(t.x, t.y, 1));
    if (town) {
      const state = town.dry ? " · OUT OF WATER" : !town.reachable ? " · cut off" : "";
      return `${town.name}${t("sietch") === "village" ? "" : " (town)"}: ${Math.round((town.reserve / town.need) * 100)}% of a day's water stored${state}`;
    }
    const st = terrain.reservoir;
    if (near(st.x, st.y, 1)) return `${st.name}: makes ${Math.round(frame.water.supply).toLocaleString()} L of water a day`;
    const field = frame.spice.fields.find((f) => near(f.x, f.y, 1));
    if (field) return `${field.name} (spice field): ${field.yield} kg a stint · predicted risk ${Math.round(field.risk * 100)}%`;
    if (frame.thumpers.some((t) => near(t.x, t.y, 1))) return "Thumper: a decoy pounding the sand to lure worms";
    const i = y * terrain.width + x;
    const ground = terrain.blocked[i] ? "Mountain (impassable)" : terrain.rock[i] ? "Rock (worms can't reach it)" : "Open sand";
    return `${ground} · predicted worm risk ${Math.round(frame.risk[i] * 100)}%`;
  };

  return (
    <div className="map-box" onMouseLeave={() => setHover(null)}>
    <canvas
      ref={ref}
      width={W}
      height={H}
      className={thumperMode ? "map thumper-mode" : "map"}
      aria-label={t(thumperMode ? "Arrakis map. Click open sand to drop a thumper." : "Arrakis map")}
      onClick={(e) => {
        if (!thumperMode) return;
        const rect = e.currentTarget.getBoundingClientRect();
        const x = Math.floor(((e.clientX - rect.left) / rect.width) * terrain.width);
        const y = Math.floor(((e.clientY - rect.top) / rect.height) * terrain.height);
        onTileClick(x, y);
      }}
      onMouseMove={(e) => {
        const rect = e.currentTarget.getBoundingClientRect();
        const x = Math.floor(((e.clientX - rect.left) / rect.width) * terrain.width);
        const y = Math.floor(((e.clientY - rect.top) / rect.height) * terrain.height);
        const text = x >= 0 && y >= 0 && x < terrain.width && y < terrain.height ? describe(x, y) : null;
        setHover(text ? { left: e.clientX - rect.left + 14, top: e.clientY - rect.top + 14, text } : null);
      }}
    />
    {hover && (
      <div className="map-tip" style={{ left: hover.left, top: hover.top }} role="tooltip">
        {t(hover.text)}
      </div>
    )}
    </div>
  );
}
