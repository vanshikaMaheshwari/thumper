import { useEffect, useRef, useState } from "react";
import { api } from "./api";
import { ControlPanel } from "./ControlPanel";
import { KIND_COLOURS, MapCanvas } from "./MapCanvas";
import { Legend } from "./Legend";
import { type Lens, LensContext, translate } from "./lens";
import { LedgerPanel } from "./LedgerPanel";
import { SpicePanel } from "./SpicePanel";
import { WaterPanel } from "./WaterPanel";
import type { TickMsg, VerifyResult } from "./types";
import { useGuidedDemo } from "./useGuidedDemo";
import { useSim } from "./useSim";

export default function App() {
  const sim = useSim();
  const [showRisk, setShowRisk] = useState(true);
  const [showWorms, setShowWorms] = useState(false);
  const [thumperMode, setThumperMode] = useState(false);
  const [verifyResult, setVerifyResult] = useState<VerifyResult | null>(null);
  const [banner, setBanner] = useState<VerifyResult | null>(null); // big result over the map
  const [ledgerVersion, setLedgerVersion] = useState(0); // bumps after a sabotage so the panel reloads
  const [notice, setNotice] = useState("");
  // Real world first: the problem this solves. Arrakis is the hackathon track's fictional skin.
  const [lens, setLens] = useState<Lens>(() => (localStorage.getItem("thumper-lens") as Lens) || "real");
  const t = (text: string) => translate(text, lens);
  useEffect(() => localStorage.setItem("thumper-lens", lens), [lens]);
  const frameRef = useRef<TickMsg | null>(null);
  frameRef.current = sim.frame;

  useEffect(() => {
    if (!banner) return;
    const id = setTimeout(() => setBanner(null), 8000);
    return () => clearTimeout(id);
  }, [banner]);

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
      setBanner(r);
      setNotice(r.ok ? `Ledger intact: all ${r.checked} records check out.` : `Ledger broken at record #${r.first_bad_index}.`);
    } catch (e) {
      setNotice((e as Error).message);
    }
  };

  const onSabotaged = () => {
    setVerifyResult(null);
    setBanner(null);
    setLedgerVersion((v) => v + 1);
  };

  const demo = useGuidedDemo({
    frame: () => frameRef.current,
    terrain: sim.terrain!,
    setShowRisk,
    setShowWorms,
    verify,
    onSabotaged,
    lens,
  });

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
    : "Hover anything on the map to see what it is. Press Drop thumper, then click the map.";
  const active = sim.frame.convoys.filter((c) => c.status !== "idle").length;

  return (
    <LensContext.Provider value={lens}>
    <div className="app">
      <header className="top">
        <div className="title">
          <h1>Thumper</h1>
          <p className="tagline">
            {lens === "real"
              ? "Relief logistics for disaster zones: predict ground collapse, route supplies around it, share water fairly, catch diverted aid."
              : "Predict the worm. Route around it. Save every drop."}
          </p>
        </div>
        <div className="segmented" role="group" aria-label="View">
          <span className="muted">View</span>
          <button className={lens === "real" ? "seg on" : "seg"} aria-pressed={lens === "real"} onClick={() => setLens("real")}
            title="The real-world problem: relief supplies and water through disaster-prone ground">
            Real world
          </button>
          <button className={lens === "arrakis" ? "seg on" : "seg"} aria-pressed={lens === "arrakis"} onClick={() => setLens("arrakis")}
            title="The hackathon track's world: sandworms, spice and sietches">
            Arrakis
          </button>
        </div>
        <span className="muted">
          tick {sim.frame.tick} · day {sim.frame.water.day} · risk model:{" "}
          {sim.frame.modelKey === "ml" ? "trained ML" : "hand-written rule"}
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
        modelKey={sim.frame.modelKey}
        models={sim.frame.models}
        demoRunning={demo.running}
        onDemo={demo.running ? demo.stop : demo.run}
        onVerify={verify}
        onSabotaged={onSabotaged}
        notify={setNotice}
      />

      <div className="layout">
        <div className="map-wrap">
          <div className="map-stage">
            <MapCanvas
              terrain={sim.terrain}
              frame={sim.frame}
              showRisk={showRisk}
              showWorms={showWorms}
              thumperMode={thumperMode}
              onTileClick={dropThumper}
            />
            {demo.caption && (
              <div className="caption" role="status" aria-live="polite">
                {demo.caption}
              </div>
            )}
            {banner && (
              <button
                className={`banner ${banner.ok ? "banner-ok" : "banner-bad"}`}
                onClick={() => setBanner(null)}
                aria-live="assertive"
                title="Click to dismiss"
              >
                {banner.ok ? (
                  <>
                    <strong>✓ Ledger intact</strong>
                    <span>All {banner.checked} records check out.</span>
                  </>
                ) : (
                  <>
                    <strong>✗ Tampering detected</strong>
                    <span>
                      {banner.tampered.length
                        ? `Record #${banner.tampered.join(", #")} was edited after it was written.`
                        : banner.broken_links.length
                          ? `The chain breaks at record #${banner.broken_links.join(", #")}.`
                          : t(
                              `History was rewritten: records #${banner.rewritten[0][0]}–#${banner.rewritten[0][1]} no longer match the fingerprint already sent to the sietches.`,
                            )}
                    </span>
                  </>
                )}
              </button>
            )}
          </div>
          <Legend showRisk={showRisk} />
          <p className="hint" role="status">
            {t(notice || hint)}
          </p>
          <details className="convoys-box">
            <summary>
              {t(`Convoys (${active} out on the sand)`)} <span className="muted">· or hover one on the map</span>
            </summary>
            <ul className="convoys">
              {sim.frame.convoys.map((c) => (
                <li key={c.id}>
                  <span className="swatch" style={{ background: KIND_COLOURS[c.kind] }} />
                  {t(`${c.name} ${c.status === "idle" ? "waiting at the station" : c.status}${
                    c.status === "moving" ? ` (${c.heading === "outbound" ? `to ${c.target}` : "home"})` : ""
                  }${c.cargo > 0 ? ` · ${c.cargo} ${c.kind === "spice" ? "kg spice" : "L water"}` : ""} · rerouted ${c.reroutes}×`)}
                </li>
              ))}
            </ul>
          </details>
        </div>

        <aside className="side">
          <section className="panel">
            <h2>Events</h2>
            <ol className="events">
              {sim.log.length === 0 && <li className="muted">{t("Nothing yet. Drop a thumper.")}</li>}
              {sim.log.map((e, i) => (
                <li key={`${e.tick}-${i}`} className={`ev-${e.kind}`}>
                  <span className="muted">t{e.tick}</span> {t(e.message)}
                </li>
              ))}
            </ol>
          </section>
          <LedgerPanel
            ledgerSize={sim.frame.ledgerSize}
            flaggedCount={sim.frame.flaggedCount}
            published={sim.frame.published}
            version={ledgerVersion}
            result={verifyResult}
            onVerify={verify}
            onSabotaged={onSabotaged}
          />
          <SpicePanel spice={sim.frame.spice} />
          <WaterPanel towns={sim.frame.towns} water={sim.frame.water} />
        </aside>
      </div>
    </div>
    </LensContext.Provider>
  );
}
