import pytest

from thumper.ledger.chain import GENESIS_HASH, Ledger, compute_hash


def make_ledger(n=5):
    ledger = Ledger()
    for i in range(n):
        ledger.append("spice", f"Convoy {i}", "Sietch Kaal", 10 * (i + 1), "kg", tick=i)
    return ledger


def test_chain_links_and_verifies():
    ledger = make_ledger()
    assert ledger.entries[0].prev_hash == GENESIS_HASH
    for prev, cur in zip(ledger.entries, ledger.entries[1:]):
        assert cur.prev_hash == prev.hash
    result = ledger.verify()
    assert result.ok and result.checked == 5
    assert result.tampered == [] and result.broken_links == []


def test_hash_is_deterministic_and_order_independent():
    a = compute_hash("x", {"b": 1, "a": 2})
    b = compute_hash("x", {"a": 2, "b": 1})
    assert a == b and len(a) == 64


def test_edit_without_rehash_flags_that_entry():
    ledger = make_ledger()
    ledger.tamper(2, amount=9999)
    result = ledger.verify()
    assert not result.ok
    assert result.tampered == [2]
    assert result.broken_links == []
    assert result.to_dict()["first_bad_index"] == 2


def test_edit_with_rehash_breaks_next_link():
    ledger = make_ledger()
    ledger.tamper(2, rehash=True, amount=9999)
    result = ledger.verify()
    assert not result.ok
    assert result.tampered == []
    assert result.broken_links == [3]


def test_editing_last_entry_with_rehash_is_detected_only_by_external_head():
    """Known limit: rewriting the newest entry and rehashing leaves no internal trace.
    Publishing the head hash (e.g. on the dashboard) is what catches this."""
    ledger = make_ledger()
    head = ledger.head_hash
    ledger.tamper(4, rehash=True, amount=1)
    assert ledger.verify().ok
    assert ledger.head_hash != head


def test_cannot_sabotage_structure_fields():
    ledger = make_ledger()
    with pytest.raises(ValueError):
        ledger.tamper(1, prev_hash="0" * 64)
    with pytest.raises(IndexError):
        ledger.tamper(99, amount=1)
