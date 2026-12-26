"""Train the worm-risk model and compare it with the hand-written baseline.

    python -m thumper.predict.train               # ~1 minute
    python -m thumper.predict.train --quick       # ~20 seconds, smaller data
    python -m thumper.predict.train --benchmark   # + convoy benchmark (~25 minutes)

Trains on simulated worlds (train seeds) and evaluates on DIFFERENT worlds (test seeds:
new maps, new worms), so the score measures generalisation, not memorising a map.
Writes models/worm_risk.joblib (picked up automatically by the server) and
models/report.json (numbers for the pitch: "why ML if you wrote the rules?").

Metrics, because worm surfacings are rare (~0.2% of tile-ticks):
- avg_precision: area under precision-recall; the main score for rare events.
- precision_top_0.5pct / 2pct: of the tiles each model flags as riskiest, how many
  really saw a worm within the next 15 ticks.
- roc_auc: reported for completeness; it is dominated by easy, quiet tiles.
"""

from __future__ import annotations

import argparse
import json

import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score, roc_auc_score

from .features import FEATURE_NAMES
from .history import generate
from .model import MODEL_PATH, BaselineRiskModel, SklearnRiskModel


def precision_at_top(y: np.ndarray, score: np.ndarray, share: float) -> float:
    k = max(1, int(len(y) * share))
    top = np.argsort(-score)[:k]
    return float(y[top].mean())


def evaluate(y: np.ndarray, score: np.ndarray) -> dict:
    return {
        "avg_precision": round(float(average_precision_score(y, score)), 4),
        "precision_top_0.5pct": round(precision_at_top(y, score, 0.005), 4),
        "precision_top_2pct": round(precision_at_top(y, score, 0.02), 4),
        "roc_auc": round(float(roc_auc_score(y, score)), 4),
    }


def make_estimator() -> HistGradientBoostingClassifier:
    # Small, heavily regularised trees: positives are rare and noisy, so a big model
    # memorises the training maps and loses to the rule on new ones.
    return HistGradientBoostingClassifier(
        max_iter=300,
        learning_rate=0.05,
        max_leaf_nodes=15,
        min_samples_leaf=200,
        l2_regularization=1.0,
        random_state=0,
    )


def collect(seeds: list[int], ticks: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    parts = [generate(ticks, s) for s in seeds]
    return tuple(np.concatenate([p[i] for p in parts]) for i in range(3))  # type: ignore[return-value]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ticks", type=int, default=3000, help="ticks per training seed")
    parser.add_argument("--train-seeds", type=int, nargs="+", default=[1, 3, 4])
    parser.add_argument("--test-seeds", type=int, nargs="+", default=[2, 5])
    parser.add_argument("--quick", action="store_true", help="1 train + 1 test seed, 1500 ticks")
    parser.add_argument("--benchmark", action="store_true", help="also count convoys lost on 12 unseen worlds (slow)")
    args = parser.parse_args()
    if args.quick:
        args.ticks, args.train_seeds, args.test_seeds = 1500, [1], [2]

    print(f"simulating training worlds {args.train_seeds} ({args.ticks} ticks each)...", flush=True)
    X_tr, y_tr, base_tr = collect(args.train_seeds, args.ticks)
    print(f"simulating test worlds {args.test_seeds} ({args.ticks * 2 // 3} ticks each)...", flush=True)
    X_te, y_te, base_te = collect(args.test_seeds, args.ticks * 2 // 3)
    if y_tr.sum() < 20 or y_te.sum() < 10:
        raise SystemExit("Too few worm surfacings to learn from; run more ticks.")

    estimator = make_estimator().fit(X_tr, y_tr)
    p_tr = estimator.predict_proba(X_tr)[:, 1]
    # Match the 99th percentile of ML probabilities to the baseline's risk at that percentile.
    risk_scale = float(np.quantile(base_tr, 0.99) / max(np.quantile(p_tr, 0.99), 1e-6))
    bundle = {"estimator": estimator, "features": FEATURE_NAMES, "risk_scale": risk_scale}

    base_eval, ml_eval = evaluate(y_te, base_te), evaluate(y_te, estimator.predict_proba(X_te)[:, 1])
    report: dict = {
        "train_seeds": args.train_seeds,
        "test_seeds": args.test_seeds,
        "train_rows": int(len(y_tr)),
        "test_rows": int(len(y_te)),
        "test_positive_rate": round(float(y_te.mean()), 5),
        "features": FEATURE_NAMES,
        "baseline_rule": base_eval,
        "ml_model": ml_eval,
        "ml_vs_baseline_avg_precision": round(ml_eval["avg_precision"] / max(base_eval["avg_precision"], 1e-9), 2),
        "risk_scale": round(risk_scale, 3),
    }

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, MODEL_PATH)

    if args.benchmark:
        from .benchmark import BENCHMARK_SEEDS, NoRiskModel, compare

        print("benchmark: convoys lost on unseen worlds with each risk model...", flush=True)
        report["convoy_benchmark"] = compare(
            [NoRiskModel(), BaselineRiskModel(), SklearnRiskModel(bundle)], seeds=BENCHMARK_SEEDS, ticks=1500
        )

    (MODEL_PATH.parent / "report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    print(f"saved {MODEL_PATH}. Restart the backend to use it (THUMPER_MODEL=baseline to switch back).")


if __name__ == "__main__":
    main()
