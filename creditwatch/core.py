"""Core logic for creditwatch: credit records, storage, expiry checks."""

from __future__ import annotations

import csv
import io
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
    remaining: float | None = None  # None means nothing spent yet

    @property
    def balance(self) -> float:
        """Amount left to spend; the full amount until spending is recorded."""
        return self.amount if self.remaining is None else self.remaining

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

    def spend(self, name: str, amount: float) -> Credit | None:
        """Record spending against a credit; returns it, or None if unknown.

        Raises ValueError for a non-positive amount or overspending the
        remaining balance, so a typo never silently corrupts the ledger.
        """
        if amount <= 0:
            raise ValueError("spend amount must be positive")
        for credit in self.credits:
            if credit.name == name:
                if amount > credit.balance:
                    raise ValueError(
                        f"cannot spend {amount:g} of {name!r}: "
                        f"only {credit.balance:g} {credit.currency} left"
                    )
                credit.remaining = round(credit.balance - amount, 10)
                self.save()
                return credit
        return None

    def sorted_by_expiry(self) -> list[Credit]:
        return sorted(self.credits, key=lambda c: c.expires)

    def expiring_soon(
        self, today: date | None = None, warn_days: int = 30
    ) -> list[Credit]:
        # A fully spent credit needs no warning, however close its expiry.
        return [
            c
            for c in self.sorted_by_expiry()
            if c.balance > 0
            and c.status(today, warn_days) in ("expiring", "expired")
        ]

    def import_credits(
        self, credits: list[Credit]
    ) -> tuple[list[Credit], list[str]]:
        """Add credits whose name is not already tracked.

        Returns (added, skipped_names). Existing records are never
        overwritten, so re-importing the same file is safe.
        """
        known = {c.name for c in self.credits}
        added: list[Credit] = []
        skipped: list[str] = []
        for credit in credits:
            date.fromisoformat(credit.expires)
            if credit.name in known:
                skipped.append(credit.name)
                continue
            self.credits.append(credit)
            known.add(credit.name)
            added.append(credit)
        if added:
            self.save()
        return added, skipped


REQUIRED_CSV_COLUMNS = ("name", "provider", "amount", "expires")


def parse_credits_csv(text: str) -> tuple[list[Credit], list[str]]:
    """Parse credits from CSV text.

    Expected header: name,provider,amount,expires with optional
    currency (default USD) and note columns. Blank lines are ignored.
    Returns (credits, errors); bad rows are reported by line number
    and skipped instead of aborting the whole import.
    """
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        return [], ["empty CSV: missing header row"]
    missing = [c for c in REQUIRED_CSV_COLUMNS if c not in reader.fieldnames]
    if missing:
        return [], [f"missing required column(s): {', '.join(missing)}"]

    credits: list[Credit] = []
    errors: list[str] = []
    for row in reader:
        line = reader.line_num
        if not any((value or "").strip() for value in row.values()):
            continue
        try:
            amount = float((row.get("amount") or "").strip())
            credit = Credit(
                name=(row.get("name") or "").strip(),
                provider=(row.get("provider") or "").strip(),
                amount=amount,
                currency=(row.get("currency") or "USD").strip() or "USD",
                expires=(row.get("expires") or "").strip(),
                note=(row.get("note") or "").strip(),
                remaining=(
                    float(row["remaining"])
                    if (row.get("remaining") or "").strip()
                    else None
                ),
            )
            if not credit.name or not credit.provider:
                raise ValueError("name and provider must not be empty")
            date.fromisoformat(credit.expires)
        except ValueError as exc:
            errors.append(f"line {line}: {exc}")
            continue
        credits.append(credit)
    return credits, errors


REQUIRED_JSON_FIELDS = ("name", "provider", "amount", "expires")


def parse_credits_json(text: str) -> tuple[list[Credit], list[str]]:
    """Parse credits from JSON text.

    Accepts either a top-level list of credit objects or an object
    with a "credits" list, e.g. a provider billing export. Each item
    needs name, provider, amount and expires (YYYY-MM-DD); currency
    (default USD) and note are optional. Returns (credits, errors);
    bad items are reported by index and skipped instead of aborting
    the whole import.
    """
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return [], [f"invalid JSON: {exc}"]
    if isinstance(data, dict):
        data = data.get("credits")
    if not isinstance(data, list):
        return [], ["expected a JSON list of credits (or an object with a 'credits' list)"]

    credits: list[Credit] = []
    errors: list[str] = []
    for index, item in enumerate(data):
        label = f"item {index + 1}"
        if not isinstance(item, dict):
            errors.append(f"{label}: expected an object")
            continue
        missing = [f for f in REQUIRED_JSON_FIELDS if f not in item]
        if missing:
            errors.append(f"{label}: missing field(s): {', '.join(missing)}")
            continue
        try:
            credit = Credit(
                name=str(item["name"]).strip(),
                provider=str(item["provider"]).strip(),
                amount=float(item["amount"]),
                currency=str(item.get("currency") or "USD").strip() or "USD",
                expires=str(item["expires"]).strip(),
                note=str(item.get("note") or "").strip(),
                remaining=(
                    float(item["remaining"])
                    if item.get("remaining") is not None
                    else None
                ),
            )
            if not credit.name or not credit.provider:
                raise ValueError("name and provider must not be empty")
            date.fromisoformat(credit.expires)
        except (TypeError, ValueError) as exc:
            errors.append(f"{label}: {exc}")
            continue
        credits.append(credit)
    return credits, errors
