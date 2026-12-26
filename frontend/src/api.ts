import type { AnomalyFlag, LedgerEntry, ThumperView, VerifyResult, WaterSummary } from "./types";

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, { headers: { "Content-Type": "application/json" }, ...init });
  } catch {
    throw new Error("Can't reach the backend. Is it running on port 8000?");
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
  ledger: () => call<{ entries: LedgerEntry[]; flags: Record<string, AnomalyFlag> }>("/api/ledger"),
  verify: () => call<VerifyResult>("/api/ledger/verify"),
  sabotage: (index: number, amount: number, rehash = false) =>
    post<LedgerEntry>("/api/ledger/sabotage", { index, amount, rehash }),
  reset: (seed?: number) => post<{ ok: boolean; seed: number }>("/api/reset", { seed }),
  pause: () => post<{ paused: boolean }>("/api/pause"),
  resume: () => post<{ paused: boolean }>("/api/resume"),
};
