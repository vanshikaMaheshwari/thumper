import type { TownView, WaterSummary } from "./types";

interface Props {
  towns: TownView[];
  water: WaterSummary;
}

const pct = (v: number) => `${Math.round(v * 100)}%`;

export function WaterPanel({ towns, water }: Props) {
  const inDrought = water.droughtFactor < 1;

  return (
    <section className="panel">
      <header className="panel-head">
        <h2>Water · day {water.day}</h2>
        {inDrought && <span className="tag warn-tag">drought</span>}
      </header>
      <p className="muted">
        {water.station} makes <strong>{water.supply.toLocaleString()} L</strong> a day for{" "}
        {water.need.toLocaleString()} L of need{inDrought ? ` (drought: ${pct(water.droughtFactor)} of normal)` : ""}.
        {inDrought && (
          <>
            {" "}
            Worst-off town gets <strong>{pct(water.fairWorstShare)}</strong> of its need with the fair LP, vs{" "}
            <strong>{pct(water.firstComeWorstShare)}</strong> first-come.
          </>
        )}
      </p>
      {towns.map((t) => (
        <div key={t.name} className="town">
          <div className="town-head">
            <strong>{t.name}</strong>
            <span className="muted">
              {pct(t.coverage)} of need today
              {!t.reachable && <span className="tag bad-tag">cut off</span>}
              {t.dry && <span className="tag bad-tag">dry</span>}
            </span>
          </div>
          <div className="bar" title={`Today's quota: ${t.quota} L of ${t.need} L needed`}>
            <div className="fill fair" style={{ width: pct(Math.min(1, t.coverage)) }} />
          </div>
          <div className="bar thin" title={`Stored: ${t.reserve} L of ${t.storage} L`}>
            <div className={`fill ${t.reserve < t.need * 0.3 ? "low" : "stored"}`} style={{ width: pct(t.reserve / t.storage) }} />
          </div>
        </div>
      ))}
      <p className="legend">
        <span className="swatch fair" /> today's quota from the LP <span className="swatch stored" /> water stored
      </p>
    </section>
  );
}
