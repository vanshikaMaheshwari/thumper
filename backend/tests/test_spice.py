import numpy as np

from thumper import config
from thumper.optimise.spice import (
    UNREACHABLE,
    assign_fields,
    expected_rate,
    nearest_fields,
    plan_value,
)
from thumper.predict.model import BaselineRiskModel
from thumper.sim.world import World


def test_risk_lowers_expected_rate():
    safe = expected_rate(cargo=100, trip_ticks=60, exposure=0.0, relaunch_ticks=40)
    risky = expected_rate(cargo=100, trip_ticks=60, exposure=0.5, relaunch_ticks=40)
    assert safe == 100 / 60
    assert risky < safe * 0.7


def test_optimiser_avoids_the_risky_near_field():
    # Field 0 is nearest for both convoys but dangerous; field 1 is a bit further and safe.
    values = np.array([[0.4, 1.0], [0.4, 0.9]])
    distances = np.array([[10.0, 20.0], [10.0, 22.0]])
    assert nearest_fields(distances) == [0, 0]
    plan = assign_fields(values, [2, 2])
    assert plan == [1, 1]
    assert plan_value(values, plan) > plan_value(values, nearest_fields(distances))


def test_capacity_and_crowding_spread_convoys():
    values = np.array([[1.0, 0.8], [1.0, 0.8]])
    assert assign_fields(values, [1, 1]) == [0, 1] or assign_fields(values, [1, 1]) == [1, 0]
    # No capacity limit, but a 2nd convoy at field 0 is worth only 50%: 1 + 0.8 beats 1 + 0.5.
    assert sorted(assign_fields(values, [2, 2], crowding=0.5)) == [0, 1]
    assert sorted(assign_fields(values, [2, 2], crowding=0.0)) == [0, 0]


def test_unreachable_fields_are_never_assigned():
    values = np.array([[UNREACHABLE, 0.5], [UNREACHABLE, UNREACHABLE]])
    assert assign_fields(values, [2, 2]) == [1, -1]
    assert nearest_fields(np.array([[np.inf, 3.0], [np.inf, np.inf]])) == [1, -1]


def test_world_has_configured_fields_and_harvesters():
    w = World(seed=3, model=BaselineRiskModel())
    spice = [c for c in w.convoys if c.kind == "spice"]
    assert len(w.terrain.fields) == config.FIELD_COUNT
    assert len(spice) == config.SPICE_CONVOY_COUNT
    counts = {}
    for c in spice:
        assert c.target in w.terrain.fields
        counts[c.target.name] = counts.get(c.target.name, 0) + 1
    assert max(counts.values()) <= config.FIELD_CAPACITY
    summary = w.tick_message()["spice"]
    assert summary["optimisedPerDay"] >= summary["nearestPerDay"] - 1e-6
    assert {a["convoy"] for a in summary["assignments"]} == {c.name for c in spice}


def test_thumper_triggers_repricing():
    w = World(seed=3, model=BaselineRiskModel())
    for _ in range(5):
        w.step()
    before = w.spice.priced_tick
    x, y = next((x, y) for y in range(w.terrain.height) for x in range(w.terrain.width) if w.terrain.is_sand(x, y))
    w.drop_thumper(x, y)
    w.step()
    assert w.spice.priced_tick > before


def test_harvesters_keep_delivering():
    w = World(seed=3, model=BaselineRiskModel())
    for _ in range(600):
        w.step()
    assert sum(e.amount for e in w.ledger.entries if e.kind == "spice") > 0
