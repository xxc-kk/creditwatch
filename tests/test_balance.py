"""Balance tracking: spend, remaining display data, import, check."""

from datetime import date

import pytest

from creditwatch.core import Credit, CreditStore, parse_credits_csv, parse_credits_json


def make_store(tmp_path):
    store = CreditStore(tmp_path / "credits.json")
    store.add(
        Credit(
            name="GCP welcome",
            provider="Google Cloud",
            amount=300,
            currency="USD",
            expires="2027-03-10",
        )
    )
    return store


def test_balance_defaults_to_full_amount(tmp_path):
    store = make_store(tmp_path)
    assert store.credits[0].balance == 300
    assert store.credits[0].remaining is None


def test_spend_reduces_balance_and_persists(tmp_path):
    store = make_store(tmp_path)
    credit = store.spend("GCP welcome", 42.5)
    assert credit.balance == 257.5
    reloaded = CreditStore(tmp_path / "credits.json")
    assert reloaded.credits[0].balance == 257.5


def test_spend_unknown_name_returns_none(tmp_path):
    assert make_store(tmp_path).spend("nope", 1) is None


def test_spend_rejects_overspend_and_non_positive(tmp_path):
    store = make_store(tmp_path)
    with pytest.raises(ValueError):
        store.spend("GCP welcome", 301)
    with pytest.raises(ValueError):
        store.spend("GCP welcome", 0)
    assert store.credits[0].balance == 300


def test_fully_spent_credit_needs_no_expiry_warning(tmp_path):
    store = make_store(tmp_path)
    store.spend("GCP welcome", 300)
    assert store.expiring_soon(today=date(2027, 3, 1), warn_days=30) == []


def test_old_ledger_without_remaining_still_loads(tmp_path):
    path = tmp_path / "credits.json"
    path.write_text(
        '[{"name": "old", "provider": "AWS", "amount": 50,'
        ' "currency": "USD", "expires": "2027-01-01", "note": ""}]',
        encoding="utf-8",
    )
    assert CreditStore(path).credits[0].balance == 50


def test_import_reads_optional_remaining():
    csv_credits, errors = parse_credits_csv(
        "name,provider,amount,expires,remaining\n"
        "a,GCP,300,2027-03-10,120\n"
        "b,AWS,50,2027-01-01,\n"
    )
    assert errors == []
    assert [c.balance for c in csv_credits] == [120, 50]

    json_credits, errors = parse_credits_json(
        '[{"name": "a", "provider": "GCP", "amount": 300,'
        ' "expires": "2027-03-10", "remaining": 120}]'
    )
    assert errors == []
    assert json_credits[0].balance == 120
