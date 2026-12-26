import numpy as np
import pytest

from thumper import config
from thumper.optimise.water import Sietch, allocate_reachable
from thumper.predict.model import BaselineRiskModel
from thumper.sim.world import World


def make_world(seed=3):
    return World(seed=seed, model=BaselineRiskModel())


def test_allocate_reachable_gives_cut_off_town_nothing():
    s = [Sietch("A", 100, 1000), Sietch("B", 100, 1000), Sietch("C", 100, 1000)]
    alloc = allocate_reachable(150, s, {"A", "C"})
    assert alloc["B"] == 0
    assert alloc["A"] == pytest.approx(75) and alloc["C"] == pytest.approx(75)


def test_normal_day_quotas_cover_full_need():
    w = make_world()
    for t in w.water.towns:
        assert t.quota == pytest.approx(t.need)
        assert t.reserve == pytest.approx(t.need * config.TOWN_START_DAYS)


def test_towns_drink_every_tick():
    w = make_world()
    town = w.water.towns[0]
    before = town.reserve
    w.water.step()
    assert town.reserve == pytest.approx(before - town.need / config.DAY_TICKS)


def test_drought_cuts_quotas_fairly():
    w = make_world()
    w.drought(0.5)
    shares = [t.quota / t.need for t in w.water.towns]
    assert max(shares) - min(shares) < 0.01  # every reachable town gets the same share
    assert sum(t.quota for t in w.water.towns) == pytest.approx(w.water.daily_supply, rel=1e-3)
    summary = w.water.summary()
    assert summary["fairWorstShare"] > summary["firstComeWorstShare"]


def test_high_risk_cuts_town_off_and_reallocates():
    w = make_world()
    w.drought(0.5)
    w.risk = np.where(w.terrain.sand, 1.0, 0.0)  # every sand tile deadly
    w.water.check_reachability()
    w.water.reallocate()
    cut = [t for t in w.water.towns if not t.reachable]
    live = [t for t in w.water.towns if t.reachable]
    # towns whose every route crosses sand are cut off and get nothing; the rest share more
    for t in cut:
        assert t.quota == 0
    if cut and live:
        assert all(t.quota / t.need > 0.5 for t in live)


def test_tankers_deliver_water_and_record_it():
    w = make_world()
    for _ in range(config.DAY_TICKS):
        w.step()
    water_entries = [e for e in w.ledger.entries if e.kind == "water"]
    assert water_entries, "a tanker should complete at least one delivery in a day"
    assert all(e.sender == w.terrain.reservoir.name for e in water_entries)
    assert w.ledger.verify().ok


def test_normal_days_keep_towns_supplied():
    w = make_world(seed=7)
    for _ in range(3 * config.DAY_TICKS):
        w.step()
    assert not any(t.dry for t in w.water.towns)
