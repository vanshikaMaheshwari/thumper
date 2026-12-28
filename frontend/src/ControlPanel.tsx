import { usePick, useT } from "./lens";
import { api } from "./api";

interface Props {
  showRisk: boolean;
  setShowRisk: (v: boolean) => void;
  showWorms: boolean;
  setShowWorms: (v: boolean) => void;
  thumperMode: boolean;
  setThumperMode: (v: boolean) => void;
  inDrought: boolean;
  paused: boolean;
  modelKey: "ml" | "rule";
  models: ("ml" | "rule")[];
  demoRunning: boolean;
  onDemo: () => void;
  onVerify: () => void;
  onSabotaged: () => void;
  notify: (message: string) => void;
}

/** Every demo action in one strip, in the order of the demo script. */
export function ControlPanel(p: Props) {
  const t = useT();
  const pick = usePick();
  const run = (action: () => Promise<unknown>) => () => action().catch((e: Error) => p.notify(e.message));

  const sabotageRandom = async () => {
    const { entries } = await api.ledger();
    if (entries.length === 0) {
      p.notify("No ledger records yet. Wait for a convoy to deliver, then try again.");
      return;
    }
    const e = entries[Math.floor(Math.random() * entries.length)];
    const forged = Math.round(e.amount * 0.5);
    await api.sabotage(e.index, forged);
    p.onSabotaged();
    p.notify(t(`Sabotaged record #${e.index}: changed ${e.amount} ${e.unit} to ${forged} ${e.unit} without fixing its hash. Press Verify.`));
  };

  return (
    <div className="controls" role="toolbar" aria-label="Simulation controls">
      <button className={p.demoRunning ? "active" : "primary"} onClick={p.onDemo}>
        {p.demoRunning ? "■ Stop demo" : "▶ Guided demo"}
      </button>
      <div className="segmented" role="group" aria-label="Risk model">
        <span className="muted">Risk model</span>
        {(["ml", "rule"] as const).map((key) => (
          <button
            key={key}
            className={p.modelKey === key ? "seg on" : "seg"}
            aria-pressed={p.modelKey === key}
            disabled={!p.models.includes(key)}
            title={key === "ml" ? (p.models.includes("ml") ? "The trained model" : "No trained model found: run the trainer") : "The hand-written rule"}
            onClick={run(() => api.setModel(key))}
          >
            {key === "ml" ? "ML" : "Rule"}
          </button>
        ))}
      </div>
      <label className="toggle">
        <input type="checkbox" checked={p.showRisk} onChange={(e) => p.setShowRisk(e.target.checked)} /> Risk heatmap
      </label>
      <button
        className={p.thumperMode ? "active" : "ghost"}
        aria-pressed={p.thumperMode}
        onClick={() => p.setThumperMode(!p.thumperMode)}
        title={t("When on, click open sand on the map to drop a thumper")}
      >
        {t(p.thumperMode ? "Thumper mode: on" : "Drop thumper")}
      </button>
      <button
        className="ghost"
        onClick={run(async () => {
          await api.drought(p.inDrought ? 1 : 0.5);
          p.notify(p.inDrought ? "Drought over." : "Drought: water supply halved. Watch the LP reshare it.");
        })}
      >
        {p.inDrought ? "End drought" : "Drought"}
      </button>
      <button className="ghost" onClick={run(sabotageRandom)}>
        Sabotage a record
      </button>
      <button className="ghost" onClick={p.onVerify}>
        Verify ledger
      </button>
      <button className="ghost" onClick={run(() => (p.paused ? api.resume() : api.pause()))}>
        {p.paused ? "Resume" : "Pause"}
      </button>
      <button className="ghost" onClick={run(() => api.reset())}>
        Reset
      </button>
      <label className="toggle" title={t("Shows the hidden true worm positions. The predictor never sees these.")}>
        <input type="checkbox" checked={p.showWorms} onChange={(e) => p.setShowWorms(e.target.checked)} /> {pick("God view", "Ground truth")}
      </label>
    </div>
  );
}
