from datetime import date
from pathlib import Path

import pytest

from creditwatch.core import Credit, CreditStore

TODAY = date(2026, 12, 10)


def make(expires: str, name: str = "test") -> Credit:
    return Credit(
        name=name, provider="Example", amount=100, currency="USD", expires=expires
    )


def test_days_left():
    assert make("2026-12-20").days_left(TODAY) == 10
    assert make("2026-12-01").days_left(TODAY) == -9


def test_status():
    assert make("2026-12-01").status(TODAY) == "expired"
    assert make("2026-12-20").status(TODAY, warn_days=30) == "expiring"
    assert make("2027-06-01").status(TODAY, warn_days=30) == "ok"


def test_store_roundtrip(tmp_path: Path):
    store = CreditStore(tmp_path / "credits.json")
    store.add(make("2027-03-10", name="welcome"))
    store.add(make("2027-12-09", name="monthly"))

    reloaded = CreditStore(tmp_path / "credits.json")
    assert [c.name for c in reloaded.sorted_by_expiry()] == ["welcome", "monthly"]


def test_store_rejects_bad_date(tmp_path: Path):
    store = CreditStore(tmp_path / "credits.json")
    with pytest.raises(ValueError):
        store.add(make("10/03/2027"))


def test_expiring_soon_and_remove(tmp_path: Path):
    store = CreditStore(tmp_path / "credits.json")
    store.add(make("2026-12-15", name="soon"))
    store.add(make("2027-12-09", name="later"))

    soon = store.expiring_soon(TODAY, warn_days=30)
    assert [c.name for c in soon] == ["soon"]

    assert store.remove("soon") is True
    assert store.remove("missing") is False
    assert [c.name for c in store.credits] == ["later"]
