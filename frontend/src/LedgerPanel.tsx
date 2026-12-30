import { usePick, useT } from "./lens";
import { useEffect, useRef, useState } from "react";
import { api } from "./api";
import type { AnomalyFlag, Fingerprint, LedgerEntry, VerifyResult } from "./types";

interface Props {
  ledgerSize: number;
  flaggedCount: number;
  published: Fingerprint | null; // latest fingerprint sent outside the server
  version: number; // bumped by the parent after an outside sabotage
  result: VerifyResult | null; // latest Verify result (shared with the control strip)
  onVerify: () => void;
  onSabotaged: () => void;
}

export function LedgerPanel({ ledgerSize, flaggedCount, published, version, result, onVerify, onSabotaged }: Props) {
  const t = useT();
  const pick = usePick();
  const [entries, setEntries] = useState<LedgerEntry[]>([]);
  const [flags, setFlags] = useState<Record<string, AnomalyFlag>>({});
  const [onlyFlagged, setOnlyFlagged] = useState(false);
  const [error, setError] = useState("");
  const scroller = useRef<HTMLDivElement>(null);

  // When Verify finds tampering, bring the bad row into view inside the table (not the page).
  useEffect(() => {
    if (!result || result.ok || result.first_bad_index === null) return;
    setOnlyFlagged(false);
    const id = setTimeout(() => {
      const box = scroller.current;
      const row = box?.querySelector<HTMLElement>(`[data-index="${result.first_bad_index}"]`);
      if (box && row) box.scrollTop = row.offsetTop - box.clientHeight / 2;
    }, 50);
    return () => clearTimeout(id);
  }, [result]);

  const load = () =>
    api
      .ledger()
      .then((r) => {
        setEntries(r.entries);
        setFlags(r.flags);
      })
      .catch((e: Error) => setError(e.message));

  useEffect(() => {
    load();
  }, [ledgerSize, flaggedCount, version]);

  const sabotage = async (entry: LedgerEntry, rehash: boolean, rewrite = false) => {
    setError("");
    try {
      await api.sabotage(entry.index, Math.round(entry.amount * 0.5), rehash, rewrite);
      onSabotaged();
      await load();
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const rewritten = result?.rewritten ?? [];
  const broken = new Set([...(result?.tampered ?? []), ...(result?.broken_links ?? [])]);
  for (const [first, last] of rewritten) for (let i = first; i <= last; i++) broken.add(i);
  const problems = [
    result?.tampered.length ? `edited entry #${result.tampered.join(", #")}` : "",
    result?.broken_links.length ? `chain breaks at #${result.broken_links.join(", #")}` : "",
    rewritten.length
      ? `records #${rewritten.map(([a, b]) => (a === b ? a : `${a}–#${b}`)).join(", #")} no longer match the published fingerprint`
      : "",
  ].filter(Boolean);
  const shown = entries.filter((e) => !onlyFlagged || flags[e.index]).reverse();
  const nFlagged = Object.keys(flags).length;

  return (
    <section className="panel">
      <header className="panel-head">
        <h2>Ledger</h2>
        <button onClick={onVerify}>Verify chain</button>
      </header>
      {result && (
        <p className={result.ok ? "ok" : "bad"} role="status">
          {result.ok
            ? `OK: all ${result.checked} entries check out.`
            : `BROKEN: ${problems.join("; ")}.`}
        </p>
      )}
      {error && <p className="bad">{error}</p>}
      <p className="fingerprint">
        {published ? (
          <>
            {t("Published fingerprint")} · {t(`day ${published.day}`)}: <code>{published.hash.slice(0, 16)}</code>
            <span className="muted">
              {" "}
              {t(`Sent by SMS to every sietch, covering records #0–#${published.index}. An insider who rewrites history can't match it.`)}
            </span>
          </>
        ) : (
          <span className="muted">
            {t("At the end of each day the ledger's fingerprint (its latest hash) is sent by SMS to every sietch.")}
          </span>
        )}
      </p>
      <p className="muted ledger-summary">
        {entries.length} records ·{" "}
        <span className={nFlagged ? "warn" : ""}>
          {nFlagged} flagged as suspicious by the anomaly detector
        </span>
        <label>
          <input type="checkbox" checked={onlyFlagged} onChange={(e) => setOnlyFlagged(e.target.checked)} /> only flagged
        </label>
      </p>
      {shown.length === 0 && (
        <p className="muted">{onlyFlagged ? "Nothing suspicious yet." : "No deliveries yet. Records appear as convoys arrive."}</p>
      )}
      <div className="ledger-scroll" ref={scroller}>
        <table>
          <thead>
            <tr>
              <th>#</th>
              <th>Delivery</th>
              <th className="num">Loaded → delivered</th>
              <th>Hash</th>
              <th>Sabotage</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((e) => {
              const flag = flags[e.index];
              return (
                <tr key={e.index} data-index={e.index} className={broken.has(e.index) ? "flagged" : ""}>
                  <td>{e.index}</td>
                  <td title={t(`${e.convoy}: ${e.sender} → ${e.receiver} at tick ${e.tick}`)}>
                    {e.kind === "spice" ? "🟠" : "💧"} {t(e.sender)} → {t(e.receiver)}
                    {flag && (
                      <span className="tag warn-tag" title={t(flag.reason)}>
                        {pick("⚠ suspicious", "⚠ possible diversion")}
                      </span>
                    )}
                    <div className="muted small-text">{t(e.convoy)}</div>
                  </td>
                  <td className="num">
                    {e.loaded} → <strong className={flag ? "warn" : ""}>{e.amount}</strong> {e.unit}
                  </td>
                  <td className="hash">{e.hash.slice(0, 8)}</td>
                  <td className="actions">
                    <button className="small" onClick={() => sabotage(e, false)} title="Halve the delivered amount, leave the hash">
                      Edit
                    </button>
                    <button className="small" onClick={() => sabotage(e, true)} title="Halve the delivered amount and rehash it">
                      Edit+rehash
                    </button>
                    <button
                      className="small"
                      onClick={() => sabotage(e, true, true)}
                      title="Insider rewrite: halve the amount and recompute every hash after it. Only the published fingerprint catches this."
                    >
                      Rewrite
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
