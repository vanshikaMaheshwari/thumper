import numpy as np
import pytest
from sklearn.dummy import DummyClassifier

from thumper.predict.features import FEATURE_NAMES, LOUD_CAP, Observation, SensorMemory
from thumper.predict.model import BaselineRiskModel, SklearnRiskModel


def blob(shape=(20, 30), x=10, y=8, strength=1.0):
    ys, xs = np.mgrid[0 : shape[0], 0 : shape[1]]
    return strength * np.exp(-((xs - x) ** 2 + (ys - y) ** 2) / 8)


def test_sensor_memory_rereading_same_tick_replaces_not_appends():
    mem = SensorMemory((20, 30))
    mem.record(1, np.zeros((20, 30)))
    mem.record(2, blob())
    mem.record(2, blob())  # e.g. a thumper dropped mid-tick forces a second read
    assert len(mem.buffer) == 2
    assert mem.loud[8, 10] == 1


def test_loud_ticks_counts_sustained_vibration_and_resets():
    mem = SensorMemory((20, 30))
    for t in range(10):
        f = mem.record(t, blob())
    assert f["loud_ticks"][8, 10] == pytest.approx(10 / LOUD_CAP)
    for t in range(10, 16):
        f = mem.record(t, np.zeros((20, 30)))
    assert f["loud_ticks"][8, 10] == 0


def test_peak_feature_is_highest_at_the_source():
    mem = SensorMemory((20, 30))
    f = mem.record(0, blob())
    peak = f["vib_peak"]
    assert peak[8, 10] == pytest.approx(peak.max())
    assert peak[8, 10] > peak[8, 13]


def make_obs():
    shape = (20, 30)
    return Observation(
        vibration=blob(), sand_depth=np.full(shape, 0.5), spice=np.zeros(shape),
        sighting_recency=np.zeros(shape), rock=np.zeros(shape, dtype=bool),
    )


def test_observation_features_have_one_column_per_name():
    assert make_obs().features().shape == (600, len(FEATURE_NAMES))


def test_sklearn_model_scales_and_zeroes_rock():
    obs = make_obs()
    obs.rock[0, 0] = True
    X = obs.features()
    y = (X[:, 0] > 0.5).astype(int)
    est = DummyClassifier(strategy="prior").fit(X, y)
    model = SklearnRiskModel({"estimator": est, "features": FEATURE_NAMES, "risk_scale": 2.0})
    risk = model.predict_grid(obs)
    assert risk[0, 0] == 0
    assert risk[5, 5] == pytest.approx(min(1.0, 2 * y.mean()))


def test_stale_model_with_other_features_is_refused():
    with pytest.raises(ValueError):
        SklearnRiskModel({"estimator": None, "features": ["vibration"], "risk_scale": 1.0})


def test_baseline_is_bounded():
    risk = BaselineRiskModel().predict_grid(make_obs())
    assert 0 <= risk.min() and risk.max() <= 1


def test_benchmark_smoke():
    from thumper.predict.benchmark import NoRiskModel, compare

    out = compare([NoRiskModel(), BaselineRiskModel()], seeds=[3], ticks=60)
    assert set(out["results"]) == {"no-risk", "baseline-rule"}
