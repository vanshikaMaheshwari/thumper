"""Hash-chained log of spice and water transactions.

hash_i = SHA-256(hash_{i-1} + canonical_json(entry_i without its hash))

verify() recomputes every hash and reports:
- tampered: entries whose stored contents no longer match their own hash (someone edited
  a field and did not rehash it), and
- broken_links: entries whose prev_hash no longer matches the entry before them (someone
  edited AND rehashed an entry, which breaks the next link), and
- rewritten: published fingerprints that the chain no longer matches. Whoever runs the
  server can edit a record and recompute every hash after it; the chain then checks out
  internally. publish() copies the head hash somewhere the operator cannot reach (in the
  story: sent by SMS to every village once a day), so a rewrite can't match it any more.
ledger/anomaly.py adds the other half: records that are valid but suspicious (cargo skimmed).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field

GENESIS_HASH = "0" * 64
HASHED_FIELDS = ("index", "tick", "kind", "convoy", "sender", "receiver", "loaded", "amount", "unit", "prev_hash")


@dataclass
class Entry:
    index: int
    tick: int
    kind: str  # "spice" | "water"
    sender: str
    receiver: str
    amount: float  # amount DELIVERED (what the receiver got)
    unit: str
    prev_hash: str
    convoy: str = ""  # who carried it
    loaded: float = 0.0  # amount LOADED at the source (harvested spice / water filled)
    hash: str = ""

    def payload(self) -> dict:
        return {k: getattr(self, k) for k in HASHED_FIELDS}

    def to_dict(self) -> dict:
        return asdict(self)


def canonical_json(payload: dict) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compute_hash(prev_hash: str, payload: dict) -> str:
    return hashlib.sha256((prev_hash + canonical_json(payload)).encode("utf-8")).hexdigest()


@dataclass
class Fingerprint:
    """A head hash published outside the server: it vouches for records #0..index."""

    index: int  # the last record it covers
    hash: str
    tick: int
    day: int

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class VerifyResult:
    ok: bool
    checked: int
    tampered: list[int]
    broken_links: list[int]
    # Published fingerprints the chain no longer matches. Each is [first, last]: the
    # records that fingerprint newly covered, so the rewrite happened somewhere in there.
    rewritten: list[list[int]] = field(default_factory=list)

    def to_dict(self) -> dict:
        first = min(self.tampered + self.broken_links + [r[0] for r in self.rewritten], default=None)
        return {**asdict(self), "first_bad_index": first}


class Ledger:
    def __init__(self) -> None:
        self.entries: list[Entry] = []
        self.published: list[Fingerprint] = []

    def publish(self, tick: int, day: int) -> Fingerprint | None:
        """Copy the current head hash out of the operator's reach. No-op if nothing new."""
        if not self.entries or (self.published and self.published[-1].index == len(self.entries) - 1):
            return None
        fp = Fingerprint(index=len(self.entries) - 1, hash=self.head_hash, tick=int(tick), day=int(day))
        self.published.append(fp)
        return fp

    @property
    def head_hash(self) -> str:
        return self.entries[-1].hash if self.entries else GENESIS_HASH

    def append(
        self,
        kind: str,
        sender: str,
        receiver: str,
        amount: float,
        unit: str,
        tick: int,
        convoy: str = "",
        loaded: float | None = None,
    ) -> Entry:
        """Record a delivery. `amount` is what arrived; `loaded` is what set off (defaults to amount)."""
        entry = Entry(
            index=len(self.entries),
            tick=int(tick),
            kind=kind,
            sender=sender,
            receiver=receiver,
            amount=round(float(amount), 2),
            unit=unit,
            prev_hash=self.head_hash,
            convoy=convoy,
            loaded=round(float(amount if loaded is None else loaded), 2),
        )
        entry.hash = compute_hash(entry.prev_hash, entry.payload())
        self.entries.append(entry)
        return entry

    def verify(self) -> VerifyResult:
        tampered, broken = [], []
        prev = GENESIS_HASH
        for i, e in enumerate(self.entries):
            if e.prev_hash != prev:
                broken.append(i)
            if compute_hash(e.prev_hash, e.payload()) != e.hash:
                tampered.append(i)
            prev = e.hash
        rewritten, start = [], 0
        for fp in self.published:
            if fp.index >= len(self.entries) or self.entries[fp.index].hash != fp.hash:
                rewritten.append([start, fp.index])
            start = fp.index + 1
        return VerifyResult(
            ok=not tampered and not broken and not rewritten,
            checked=len(self.entries),
            tampered=tampered,
            broken_links=broken,
            rewritten=rewritten,
        )

    def tamper(self, index: int, rehash: bool = False, rewrite: bool = False, **changes) -> Entry:
        """SABOTAGE for the demo: edit an entry in place, bypassing append().

        rehash=False: a clumsy saboteur; the entry's own hash stops matching.
        rehash=True: a careful saboteur recomputes that entry's hash; the NEXT entry's
        prev_hash link breaks instead.
        rewrite=True: an insider who runs the server recomputes that hash and every one
        after it. The chain checks out internally; only a published fingerprint catches it.
        """
        if not 0 <= index < len(self.entries):
            raise IndexError(f"no ledger entry {index}")
        entry = self.entries[index]
        for key, value in changes.items():
            if key not in HASHED_FIELDS or key in ("index", "prev_hash"):
                raise ValueError(f"cannot sabotage field {key!r}")
            setattr(entry, key, value)
        if rehash or rewrite:
            entry.hash = compute_hash(entry.prev_hash, entry.payload())
        if rewrite:
            for nxt in self.entries[index + 1 :]:
                nxt.prev_hash = self.entries[nxt.index - 1].hash
                nxt.hash = compute_hash(nxt.prev_hash, nxt.payload())
        return entry

    def to_list(self) -> list[dict]:
        return [e.to_dict() for e in self.entries]
