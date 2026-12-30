import type { AnomalyFlag, Fingerprint, LedgerEntry, ThumperView, VerifyResult, WaterSummary } from "./types";

/** Where the backend lives. Empty in development (Vite proxies /api and /ws); set
 * VITE_BACKEND_URL (e.g. https://thumper-api.onrender.com) when the frontend is hosted apart. */
export const BACKEND_URL = (import.meta.env.VITE_BACKEND_URL ?? "").replace(/\/$/, "");

export function socketUrl(): string {
  if (BACKEND_URL) return BACKEND_URL.replace(/^http/, "ws") + "/ws";
  const proto = location.protocol === "https:" ? "wss" : "ws";
  return `${proto}://${location.host}/ws`;
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(BACKEND_URL + path, { headers: { "Content-Type": "application/json" }, ...init });
  } catch {
    throw new Error("Can't reach the backend. Is it running?");
  }
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = typeof body.detail === "string" ? body.detail : "The request failed. Try again.";
    throw new Error(detail);
  }
  return body as T;
}

const post = <T>(path: string, data: unknown = {}) => call<T>(path, { method: "POST", body: JSON.stringify(data) });

export const api = {
  dropThumper: (x: number, y: number) => post<ThumperView>("/api/thumper", { x, y }),
  drought: (factor: number) => post<WaterSummary>("/api/drought", { factor }),
  ledger: () =>
    call<{ entries: LedgerEntry[]; flags: Record<string, AnomalyFlag>; published: Fingerprint[] }>("/api/ledger"),
  verify: () => call<VerifyResult>("/api/ledger/verify"),
  /** rehash: fix that record's own hash. rewrite: insider recomputes every hash after it too. */
  sabotage: (index: number, amount: number, rehash = false, rewrite = false) =>
    post<LedgerEntry>("/api/ledger/sabotage", { index, amount, rehash, rewrite }),
  reset: (seed?: number) => post<{ ok: boolean; seed: number }>("/api/reset", { seed }),
  pause: () => post<{ paused: boolean }>("/api/pause"),
  setModel: (name: "ml" | "rule") => post<{ model: string; modelKey: string }>("/api/model", { name }),
  resume: () => post<{ paused: boolean }>("/api/resume"),
};
