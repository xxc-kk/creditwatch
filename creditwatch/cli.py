"""Command line interface for creditwatch."""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from .core import Credit, CreditStore

DEFAULT_STORE = Path.home() / ".creditwatch" / "credits.json"


def _fmt(credit: Credit, today: date, warn_days: int) -> str:
    left = credit.days_left(today)
    status = credit.status(today, warn_days)
    marker = {"expired": "EXPIRED", "expiring": "EXPIRING", "ok": "ok"}[status]
    when = f"{left} days left" if left >= 0 else f"expired {-left} days ago"
    return (
        f"[{marker}] {credit.name} ({credit.provider}): "
        f"{credit.amount:g} {credit.currency}, expires {credit.expires} ({when})"
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="creditwatch",
        description="Track cloud/API credits and warn before they expire.",
    )
    parser.add_argument(
        "--store",
        type=Path,
        default=DEFAULT_STORE,
        help=f"JSON store path (default: {DEFAULT_STORE})",
    )
    parser.add_argument(
        "--warn-days",
        type=int,
        default=30,
        help="Warn when a credit expires within this many days (default: 30)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="Add a credit")
    p_add.add_argument("name", help="Short name, e.g. 'GCP welcome credit'")
    p_add.add_argument("--provider", required=True, help="e.g. 'Google Cloud'")
    p_add.add_argument("--amount", required=True, type=float)
    p_add.add_argument("--currency", default="USD")
    p_add.add_argument("--expires", required=True, help="Expiry date, YYYY-MM-DD")
    p_add.add_argument("--note", default="")

    p_list = sub.add_parser("list", help="List all credits by expiry date")
    p_list.add_argument(
        "--warn-days",
        type=int,
        default=argparse.SUPPRESS,
        help="Warn when a credit expires within this many days (default: 30)",
    )

    p_check = sub.add_parser(
        "check", help="Exit non-zero if any credit is expired or expiring soon"
    )
    p_check.add_argument(
        "--quiet",
        action="store_true",
        help="Print only credits that need attention",
    )
    p_check.add_argument(
        "--warn-days",
        type=int,
        default=argparse.SUPPRESS,
        help="Warn when a credit expires within this many days (default: 30)",
    )

    p_rm = sub.add_parser("remove", help="Remove a credit by name")
    p_rm.add_argument("name")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    store = CreditStore(args.store)
    today = date.today()

    if args.command == "add":
        credit = Credit(
            name=args.name,
            provider=args.provider,
            amount=args.amount,
            currency=args.currency,
            expires=args.expires,
            note=args.note,
        )
        try:
            store.add(credit)
        except ValueError:
            print(f"Invalid expiry date: {args.expires} (want YYYY-MM-DD)")
            return 2
        print(f"Added: {_fmt(credit, today, args.warn_days)}")
        return 0

    if args.command == "list":
        if not store.credits:
            print("No credits tracked yet. Add one with: creditwatch add ...")
            return 0
        for credit in store.sorted_by_expiry():
            print(_fmt(credit, today, args.warn_days))
        return 0

    if args.command == "check":
        attention = store.expiring_soon(today, args.warn_days)
        if not args.quiet:
            for credit in store.sorted_by_expiry():
                print(_fmt(credit, today, args.warn_days))
        else:
            for credit in attention:
                print(_fmt(credit, today, args.warn_days))
        if attention:
            print(
                f"{len(attention)} credit(s) need attention "
                f"(expired or expiring within {args.warn_days} days)."
            )
            return 1
        print("All credits are fine.")
        return 0

    if args.command == "remove":
        if store.remove(args.name):
            print(f"Removed: {args.name}")
            return 0
        print(f"No credit named: {args.name}")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
