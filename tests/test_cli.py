from pathlib import Path

from creditwatch.cli import main


def test_check_accepts_warn_days_after_subcommand(tmp_path: Path):
    store = tmp_path / "credits.json"
    assert (
        main(
            [
                "--store",
                str(store),
                "add",
                "welcome",
                "--provider",
                "Example",
                "--amount",
                "300",
                "--expires",
                "2999-01-01",
            ]
        )
        == 0
    )
    # Documented form: `creditwatch check --warn-days 30`
    assert main(["--store", str(store), "check", "--warn-days", "30"]) == 0
