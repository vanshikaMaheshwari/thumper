import { useState } from "react";
import { api } from "./api";
import { ControlPanel } from "./ControlPanel";
import { KIND_COLOURS, MapCanvas } from "./MapCanvas";
import { LedgerPanel } from "./LedgerPanel";
import { SpicePanel } from "./SpicePanel";
import { WaterPanel } from "./WaterPanel";
import type { VerifyResult } from "./types";
import { useSim } from "./useSim";

export default function App() {
  const sim = useSim();
  const [showRisk, setShowRisk] = useState(true);
  const [showWorms, setShowWorms] = useState(false);
  const [thumperMode, setThumperMode] = useState(false);
  const [verifyResult, setVerifyResult] = useState<VerifyResult | null>(null);
  const [ledgerVersion, setLedgerVersion] = useState(0); // bumps after a sabotage so the panel reloads
  const [notice, setNotice] = useState("");

  const dropThumper = async (x: number, y: number) => {
    try {
      const t = await api.dropThumper(x, y);
      setNotice(`Thumper #${t.id} pounding at (${x}, ${y}). Watch the convoys reroute.`);
    } catch (e) {
      setNotice((e as Error).message);
    }
  };

  const verify = async () => {
    try {
      const r = await api.verify();
      setVerifyResult(r);
      setNotice(r.ok ? `Ledger intact: all ${r.checked} records check out.` : `Ledger broken at record #${r.first_bad_index}.`);
    } catch (e) {
      setNotice((e as Error).message);
    }
  };

  if (!sim.terrain || !sim.frame) {
    return (
      <main className="loading">
        <h1>Thumper</h1>
        <p>{sim.connected ? "Loading the desert…" : "Connecting to the backend…"}</p>
      </main>
    );
  }

  const hint = thumperMode
    ? "Thumper mode: click open sand on the map to drop a thumper."
    : "Press Drop thumper, then click the map.";

  return (
    <div className="app">
      <header className="top">
        <h1>Thumper</h1>
        <span className="muted">
          tick {sim.frame.tick} · day {sim.frame.water.day} · risk model: {sim.model}
        </span>
        <span className={sim.paused ? "pill" : sim.connected ? "pill live" : "pill"}>
          {sim.paused ? "paused" : sim.connected ? "live" : "reconnecting"}
        </span>
      </header>

      <ControlPanel
        showRisk={showRisk}
        setShowRisk={setShowRisk}
        showWorms={showWorms}
        setShowWorms={setShowWorms}
        thumperMode={thumperMode}
        setThumperMode={setThumperMode}
        inDrought={sim.frame.water.droughtFactor < 1}
        paused={sim.paused}
        onVerify={verify}
        onSabotaged={() => {
          setVerifyResult(null);
          setLedgerVersion((v) => v + 1);
        }}
        notify={setNotice}
      />

      <div className="layout">
        <div className="map-wrap">
          <MapCanvas
            terrain={sim.terrain}
            frame={sim.frame}
            showRisk={showRisk}
            showWorms={showWorms}
            thumperMode={thumperMode}
            onTileClick={dropThumper}
          />
          <p className="hint" role="status">
            {notice || hint}
          </p>
          <ul className="convoys">
            {sim.frame.convoys.map((c) => (
              <li key={c.id}>
                <span className="swatch" style={{ background: KIND_COLOURS[c.kind] }} />
                <strong>{c.name}</strong> {c.status === "idle" ? "waiting at the station" : c.status}
                {c.status === "moving" && ` (${c.heading === "outbound" ? `to ${c.target}` : "home"})`}
                {c.cargo > 0 && ` · ${c.cargo} ${c.kind === "spice" ? "kg spice" : "L water"}`} · rerouted {c.reroutes}×
              </li>
            ))}
          </ul>
        </div>

        <aside className="side">
          <section className="panel">
            <h2>Events</h2>
            <ol className="events">
              {sim.log.length === 0 && <li className="muted">Nothing yet. Drop a thumper.</li>}
              {sim.log.map((e, i) => (
                <li key={`${e.tick}-${i}`} className={`ev-${e.kind}`}>
                  <span className="muted">t{e.tick}</span> {e.message}
                </li>
              ))}
            </ol>
          </section>
          <SpicePanel spice={sim.frame.spice} />
          <WaterPanel towns={sim.frame.towns} water={sim.frame.water} />
          <LedgerPanel
            ledgerSize={sim.frame.ledgerSize}
            flaggedCount={sim.frame.flaggedCount}
            version={ledgerVersion}
            result={verifyResult}
            onVerify={verify}
            onSabotaged={() => {
              setVerifyResult(null);
              setLedgerVersion((v) => v + 1);
            }}
          />
        </aside>
      </div>
    </div>
  );
}
