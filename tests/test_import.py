from pathlib import Path

from creditwatch.cli import main
from creditwatch.core import (
    Credit,
    CreditStore,
    parse_credits_csv,
    parse_credits_json,
)

CSV_TEXT = """name,provider,amount,currency,expires,note
GCP welcome credit,Google Cloud,47762,JPY,2027-03-10,Welcome credit
Pro monthly credit,Google Cloud,1593,JPY,2027-12-09,
"""


def test_parse_credits_csv():
    credits, errors = parse_credits_csv(CSV_TEXT)
    assert errors == []
    assert [c.name for c in credits] == ["GCP welcome credit", "Pro monthly credit"]
    assert credits[0].amount == 47762
    assert credits[0].currency == "JPY"


def test_parse_credits_csv_reports_bad_rows():
    text = "name,provider,amount,expires\nBad,Example,not-a-number,2027-01-01\n"
    credits, errors = parse_credits_csv(text)
    assert credits == []
    assert len(errors) == 1
    assert "line 2" in errors[0]


def test_parse_credits_csv_requires_columns():
    credits, errors = parse_credits_csv("name,amount\nX,1\n")
    assert credits == []
    assert "missing required column" in errors[0]


def test_import_skips_duplicates(tmp_path: Path):
    store = CreditStore(tmp_path / "credits.json")
    store.add(
        Credit(
            name="GCP welcome credit",
            provider="Google Cloud",
            amount=1,
            currency="USD",
            expires="2999-01-01",
        )
    )
    credits, errors = parse_credits_csv(CSV_TEXT)
    assert errors == []
    added, skipped = store.import_credits(credits)
    assert [c.name for c in added] == ["Pro monthly credit"]
    assert skipped == ["GCP welcome credit"]


JSON_TEXT = """[
  {"name": "GCP welcome credit", "provider": "Google Cloud",
   "amount": 47762, "currency": "JPY", "expires": "2027-03-10",
   "note": "Welcome credit"},
  {"name": "Pro monthly credit", "provider": "Google Cloud",
   "amount": 1593, "currency": "JPY", "expires": "2027-12-09"}
]"""


def test_parse_credits_json():
    credits, errors = parse_credits_json(JSON_TEXT)
    assert errors == []
    assert [c.name for c in credits] == ["GCP welcome credit", "Pro monthly credit"]
    assert credits[0].amount == 47762


def test_parse_credits_json_accepts_credits_wrapper():
    credits, errors = parse_credits_json('{"credits": ' + JSON_TEXT + "}")
    assert errors == []
    assert len(credits) == 2


def test_parse_credits_json_reports_bad_items():
    text = '[{"name": "Bad", "provider": "Example", "amount": "x", "expires": "2027-01-01"}, {"name": "Missing fields"}]'
    credits, errors = parse_credits_json(text)
    assert credits == []
    assert len(errors) == 2
    assert "item 1" in errors[0]
    assert "item 2" in errors[1]


def test_parse_credits_json_rejects_invalid_json():
    credits, errors = parse_credits_json("not json")
    assert credits == []
    assert "invalid JSON" in errors[0]


def test_cli_import_json(tmp_path: Path):
    store = tmp_path / "credits.json"
    json_file = tmp_path / "credits-import.json"
    json_file.write_text(JSON_TEXT, encoding="utf-8")
    assert main(["--store", str(store), "import", str(json_file)]) == 0
    # Re-importing the same file adds nothing and still succeeds.
    assert main(["--store", str(store), "import", str(json_file)]) == 0
    assert main(["--store", str(store), "list"]) == 0


def test_cli_import(tmp_path: Path):
    store = tmp_path / "credits.json"
    csv_file = tmp_path / "credits.csv"
    csv_file.write_text(CSV_TEXT, encoding="utf-8")
    assert main(["--store", str(store), "import", str(csv_file)]) == 0
    # Re-importing the same file adds nothing and still succeeds.
    assert main(["--store", str(store), "import", str(csv_file)]) == 0
    assert main(["--store", str(store), "list"]) == 0
