"""Worm-risk models. Any model with `predict_grid(obs) -> (H, W) array in 0..1` plugs in.

- BaselineRiskModel: a hand-written rule. It is also the BASELINE the ML model must beat.
- SklearnRiskModel: trained by `python -m thumper.predict.train` on simulated history.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Protocol

import numpy as np
from threadpoolctl import threadpool_limits

from .features import FEATURE_NAMES, Observation

log = logging.getLogger(__name__)
MODEL_PATH = Path(__file__).resolve().parents[2] / "models" / "worm_risk.joblib"


class RiskModel(Protocol):
    name: str

    def predict_grid(self, obs: Observation) -> np.ndarray: ...


def _sigmoid(z: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-z))


class BaselineRiskModel:
    """Rule of thumb: loud, deep, spicy, recently-active sand is dangerous."""

    name = "baseline-rule"

    def predict_grid(self, obs: Observation) -> np.ndarray:
        z = -4.5 + 5.0 * obs.vibration + 1.5 * obs.sand_depth + 1.0 * obs.spice + 2.5 * obs.sighting_recency
        risk = _sigmoid(z)
        risk[obs.rock] = 0.0
        return risk


class SklearnRiskModel:
    """A trained classifier. The saved bundle holds the estimator, the feature list it was
    trained on, and `risk_scale`, which maps its small surfacing probabilities onto the same
    0..1 range as the baseline (matched at the 99th percentile) so lambda means the same."""

    def __init__(self, bundle: dict):
        if list(bundle["features"]) != FEATURE_NAMES:
            raise ValueError("model was trained on different features; retrain it")
        self.estimator = bundle["estimator"]
        self.risk_scale = float(bundle["risk_scale"])
        self.name = f"ml:{type(self.estimator).__name__}"

    def predict_grid(self, obs: Observation) -> np.ndarray:
        # One thread: 2,400 tiles is too little work to split, and spreading it over OpenMP
        # threads caused occasional half-second stalls when the CPU was busy.
        with threadpool_limits(1):
            proba = self.estimator.predict_proba(obs.features())[:, 1]
        risk = np.clip(proba.reshape(obs.vibration.shape) * self.risk_scale, 0.0, 1.0)
        risk[obs.rock] = 0.0
        return risk


def load_model() -> RiskModel:
    """Use the trained model if one exists (and THUMPER_MODEL isn't 'baseline')."""
    if os.environ.get("THUMPER_MODEL", "").lower() == "baseline" or not MODEL_PATH.exists():
        return BaselineRiskModel()
    try:
        import joblib

        return SklearnRiskModel(joblib.load(MODEL_PATH))
    except Exception:  # a stale or broken model file must not take the demo down
        log.exception("Could not load %s; falling back to the baseline rule", MODEL_PATH)
        return BaselineRiskModel()
