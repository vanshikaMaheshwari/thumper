"""Suspicious-transaction detection: the other half of ledger security.

The hash chain (chain.py) proves a record wasn't EDITED after it was written. It can't tell
whether a record was honest in the first place: a crew that skims cargo writes a perfectly
valid record that just shows less arriving than was loaded.

This module fits an IsolationForest, per cargo kind, on (loaded, delivered, delivered/loaded)
and flags records that are outliers AND show a real shortfall. Small losses on the road are
normal (spillage, evaporation), so the model learns what "normal" looks like from the ledger
itself instead of using a hand-picked threshold.
"""

from __future__ import annotations

import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

from .. import config
from .chain import Entry


def _features(entries: list[Entry]) -> np.ndarray:
    loaded = np.array([e.loaded for e in entries], dtype=float)
    delivered = np.array([e.amount for e in entries], dtype=float)
    ratio = delivered / np.maximum(loaded, 1e-9)
    return np.column_stack([loaded, delivered, ratio])


def detect(entries: list[Entry]) -> dict[int, dict]:
    """Return {ledger index: {"score", "ratio", "reason"}} for suspicious records."""
    flags: dict[int, dict] = {}
    for kind in sorted({e.kind for e in entries}):
        group = [e for e in entries if e.kind == kind and e.loaded > 0]
        if len(group) < config.ANOMALY_MIN_RECORDS:
            continue  # too few records to know what normal looks like
        X = StandardScaler().fit_transform(_features(group))
        forest = IsolationForest(n_estimators=30, contamination=config.ANOMALY_CONTAMINATION, random_state=0)
        outlier = forest.fit_predict(X) == -1
        scores = -forest.score_samples(X)  # higher = more unusual
        for e, out, score in zip(group, outlier, scores):
            ratio = e.amount / e.loaded
            if out and ratio < config.ANOMALY_MAX_RATIO:
                flags[e.index] = {
                    "score": round(float(score), 3),
                    "ratio": round(ratio, 3),
                    "reason": f"{e.convoy or e.sender} delivered {ratio:.0%} of what was loaded",
                }
    return flags
