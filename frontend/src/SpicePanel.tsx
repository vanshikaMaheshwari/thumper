import { usePick, useT } from "./lens";
import { KIND_COLOURS } from "./MapCanvas";
import type { SpiceSummary } from "./types";

const pct = (v: number) => `${Math.round(v * 100)}%`;

/** Which harvester works which field, and what the optimiser expects to gain over a naive plan. */
export function SpicePanel({ spice }: { spice: SpiceSummary }) {
  const t = useT();
  const pick = usePick();
  const gain = spice.nearestPerDay > 0 ? spice.optimisedPerDay / spice.nearestPerDay - 1 : 0;
  const crew = (field: string) => spice.assignments.filter((a) => a.field === field && a.status !== "lost").length;

  return (
    <section className="panel">
      <header className="panel-head">
        <h2>{t("Spice dispatch")}</h2>
        <span className="muted">{spice.mode === "optimise" ? "optimiser" : "nearest field"}</span>
      </header>
      <p className="muted">
        Expected haul with this plan: <strong>{Math.round(spice.optimisedPerDay)} kg/day</strong>, vs{" "}
        {Math.round(spice.nearestPerDay)} kg/day sending each {t("harvester")} to its nearest {pick("field", "depot")}
        {gain > 0.005 ? (
          <>
            {" "}
            (<strong className="ok-text">+{pct(gain)}</strong>)
          </>
        ) : (
          " (the nearest fields are already the best right now)"
        )}
        . Re-priced at tick {spice.pricedTick}.
      </p>
      <table>
        <thead>
          <tr>
            <th>Convoy</th>
            <th>Field</th>
            <th className="num">kg/day</th>
            <th className="num">Loss risk</th>
          </tr>
        </thead>
        <tbody>
          {spice.assignments.map((a) => (
            <tr key={a.id}>
              <td>
                <span className="swatch" style={{ background: KIND_COLOURS.spice }} />
                {t(a.convoy)}
              </td>
              <td>{a.status === "lost" ? <span className="muted">lost, relaunching</span> : a.field}</td>
              <td className="num">{a.status === "lost" ? "–" : Math.round(a.perDay)}</td>
              <td className={`num ${a.loss !== null && a.loss > 0.25 ? "warn" : ""}`}>
                {a.loss === null ? "–" : pct(a.loss)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <ul className="field-list">
        {spice.fields.map((f) => (
          <li key={f.name}>
            <strong>{f.name}</strong> · {f.yield} kg a load · {t("worm risk")} {pct(f.risk)} · {crew(f.name)} working
          </li>
        ))}
      </ul>
    </section>
  );
}
