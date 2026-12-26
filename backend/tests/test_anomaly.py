import numpy as np

from thumper import config
from thumper.ledger.anomaly import detect
from thumper.ledger.chain import Ledger
from thumper.predict.model import BaselineRiskModel
from thumper.sim.world import World


def honest_ledger(n=20, seed=0):
    rng = np.random.default_rng(seed)
    ledger = Ledger()
    for i in range(n):
        loaded = float(rng.uniform(40, 100))
        delivered = loaded * (1 - rng.uniform(*config.ROAD_LOSS))
        ledger.append("spice", "Red Flats", "Sietch Kaal", delivered, "kg", i, convoy="Convoy Amber", loaded=loaded)
    return ledger


def test_honest_ledger_has_no_flags():
    assert detect(honest_ledger().entries) == {}


def test_skimmed_record_is_flagged_with_reason():
    ledger = honest_ledger()
    ledger.append("spice", "Red Flats", "Sietch Kaal", 50, "kg", 99, convoy="Convoy Basalt", loaded=80)
    flags = detect(ledger.entries)
    assert list(flags) == [20]
    assert flags[20]["ratio"] == 0.625
    assert "Convoy Basalt delivered 62%" in flags[20]["reason"]


def test_too_few_records_means_no_judgement():
    ledger = Ledger()
    for i in range(config.ANOMALY_MIN_RECORDS - 2):  # plus the skim below = one short
        ledger.append("water", "Station", "Town", 4000, "L", i, loaded=4000)
    ledger.append("water", "Station", "Town", 1000, "L", 9, loaded=4000)
    assert detect(ledger.entries) == {}


def test_kinds_are_judged_separately():
    """Spice loads are ~50 kg and water loads ~5000 L; mixing them would hide skims."""
    ledger = honest_ledger()
    for i in range(10):
        ledger.append("water", "Station", "Town", 4000 * 0.99, "L", 100 + i, loaded=4000)
    ledger.append("water", "Station", "Town", 2800, "L", 200, loaded=4000)
    flags = detect(ledger.entries)
    assert list(flags) == [len(ledger.entries) - 1]


def test_new_fields_are_covered_by_the_hash():
    ledger = honest_ledger(5)
    ledger.tamper(2, loaded=1.0)
    assert ledger.verify().tampered == [2]


def test_world_flags_skims_without_false_alarms():
    w = World(seed=3, model=BaselineRiskModel())
    for _ in range(900):
        w.step()
    w.audit()  # the live server does this in a background thread
    skimmed = {e.index for e in w.ledger.entries if e.amount / e.loaded < 0.9}
    assert skimmed, "this seed should include at least one skimmed delivery"
    assert set(w.flagged) <= skimmed  # no false alarms
    assert len(set(w.flagged) & skimmed) >= 0.7 * len(skimmed)
