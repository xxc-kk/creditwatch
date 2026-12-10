"""Core logic for creditwatch: credit records, storage, expiry checks."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path


@dataclass
class Credit:
    """A single credit grant, e.g. a cloud welcome credit or API grant."""

    name: str
    provider: str
    amount: float
    currency: str
    expires: str  # ISO date, YYYY-MM-DD
    note: str = ""

    def days_left(self, today: date | None = None) -> int:
        """Days until expiry; negative means already expired."""
        today = today or date.today()
        return (date.fromisoformat(self.expires) - today).days

    def status(self, today: date | None = None, warn_days: int = 30) -> str:
        """One of: expired, expiring, ok."""
        left = self.days_left(today)
        if left < 0:
            return "expired"
        if left <= warn_days:
            return "expiring"
        return "ok"


class CreditStore:
    """JSON-file backed collection of Credit records."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.credits: list[Credit] = []
        if self.path.exists():
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            self.credits = [Credit(**item) for item in raw]

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = [asdict(c) for c in self.credits]
        self.path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def add(self, credit: Credit) -> None:
        # Validate the date early so bad input never reaches disk.
        date.fromisoformat(credit.expires)
        self.credits.append(credit)
        self.save()

    def remove(self, name: str) -> bool:
        before = len(self.credits)
        self.credits = [c for c in self.credits if c.name != name]
        if len(self.credits) != before:
            self.save()
            return True
        return False

    def sorted_by_expiry(self) -> list[Credit]:
        return sorted(self.credits, key=lambda c: c.expires)

    def expiring_soon(
        self, today: date | None = None, warn_days: int = 30
    ) -> list[Credit]:
        return [
            c
            for c in self.sorted_by_expiry()
            if c.status(today, warn_days) in ("expiring", "expired")
        ]
