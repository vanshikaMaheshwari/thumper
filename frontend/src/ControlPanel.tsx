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
  onVerify: () => void;
  onSabotaged: () => void;
  notify: (message: string) => void;
}

/** Every demo action in one strip, in the order of the demo script. */
export function ControlPanel(p: Props) {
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
    p.notify(`Sabotaged record #${e.index}: changed ${e.amount} ${e.unit} to ${forged} ${e.unit} without fixing its hash. Press Verify.`);
  };

  return (
    <div className="controls" role="toolbar" aria-label="Simulation controls">
      <label className="toggle">
        <input type="checkbox" checked={p.showRisk} onChange={(e) => p.setShowRisk(e.target.checked)} /> Risk heatmap
      </label>
      <button
        className={p.thumperMode ? "active" : "ghost"}
        aria-pressed={p.thumperMode}
        onClick={() => p.setThumperMode(!p.thumperMode)}
        title="When on, click open sand on the map to drop a thumper"
      >
        {p.thumperMode ? "Thumper mode: on" : "Drop thumper"}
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
      <label className="toggle" title="Shows the hidden true worm positions. The predictor never sees these.">
        <input type="checkbox" checked={p.showWorms} onChange={(e) => p.setShowWorms(e.target.checked)} /> God view
      </label>
    </div>
  );
}
