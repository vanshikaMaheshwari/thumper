import pytest

from thumper.optimise.water import Sietch, first_come_allocate, max_min_allocate, worst_share


def test_equal_shares_without_caps():
    s = [Sietch("A", 100, 1000), Sietch("B", 300, 1000)]
    alloc = max_min_allocate(200, s)
    assert alloc["A"] == pytest.approx(50)
    assert alloc["B"] == pytest.approx(150)


def test_capped_sietch_frees_water_for_others():
    s = [Sietch("A", 100, 1000), Sietch("B", 100, 20), Sietch("C", 100, 1000)]
    alloc = max_min_allocate(150, s)
    assert alloc["B"] == pytest.approx(20)  # its pipeline can't take more
    assert alloc["A"] == pytest.approx(65)
    assert alloc["C"] == pytest.approx(65)
    assert sum(alloc.values()) == pytest.approx(150)


def test_never_exceeds_need_when_supply_is_plentiful():
    s = [Sietch("A", 100, 1000), Sietch("B", 50, 1000)]
    alloc = max_min_allocate(1000, s)
    assert alloc == {"A": 100, "B": 50}


def test_fair_beats_first_come_on_worst_share():
    s = [Sietch("A", 600, 600), Sietch("B", 400, 160), Sietch("C", 750, 750), Sietch("D", 300, 300)]
    supply = 0.55 * sum(x.need for x in s)
    fair = max_min_allocate(supply, s)
    naive = first_come_allocate(supply, s)
    assert worst_share(fair, s) > worst_share(naive, s)
    assert sum(fair.values()) <= supply + 0.5
