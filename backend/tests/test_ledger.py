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


def test_insider_rewrite_passes_internal_check_without_a_fingerprint():
    """Why publishing matters: an insider who recomputes every hash leaves a valid chain."""
    ledger = make_ledger()
    ledger.tamper(1, rewrite=True, amount=1)
    assert ledger.verify().ok


def test_published_fingerprint_catches_insider_rewrite():
    ledger = make_ledger()
    ledger.publish(tick=150, day=1)  # covers #0-#4
    ledger.append("water", "Station", "Sietch Kaal", 500, "L", tick=151)
    ledger.publish(tick=300, day=2)  # covers #5
    ledger.tamper(1, rewrite=True, amount=1)
    result = ledger.verify()
    assert result.tampered == [] and result.broken_links == []  # internally consistent...
    assert not result.ok  # ...but it no longer matches what was published
    assert result.rewritten == [[0, 4], [5, 5]]
    assert result.to_dict()["first_bad_index"] == 0


def test_published_fingerprint_closes_the_newest_entry_gap():
    ledger = make_ledger()
    ledger.publish(tick=150, day=1)
    ledger.tamper(4, rehash=True, amount=1)
    assert ledger.verify().rewritten == [[0, 4]]


def test_deleting_published_records_is_caught():
    ledger = make_ledger()
    ledger.publish(tick=150, day=1)
    del ledger.entries[3:]
    assert ledger.verify().rewritten == [[0, 4]]


def test_publish_is_a_noop_with_nothing_new():
    ledger = Ledger()
    assert ledger.publish(tick=150, day=1) is None
    ledger = make_ledger()
    assert ledger.publish(tick=150, day=1) is not None
    assert ledger.publish(tick=300, day=2) is None
    assert len(ledger.published) == 1


def test_untouched_ledger_with_fingerprints_verifies_ok():
    ledger = make_ledger()
    ledger.publish(tick=150, day=1)
    assert ledger.verify().ok
