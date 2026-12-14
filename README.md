# creditwatch

Track cloud and API credits in one place, and get warned before they expire.

Cloud providers hand out credits with quiet expiry dates: welcome credits,
monthly developer grants, promotional balances. They are easy to forget and
painful to lose. `creditwatch` keeps a small local ledger of your credits
and tells you which ones need attention, so a $300 welcome credit never
silently expires again.

## Features

- Add credits from any provider (Google Cloud, OpenAI, AWS, ...)
- List credits sorted by expiry date with days remaining
- `check` mode for cron/CI: exits non-zero when a credit is expired or
  expiring within a configurable window
- Bulk-import credits from CSV or JSON billing exports
- Balance tracking: record spending and see what is left; fully spent
  credits stop triggering expiry warnings
- Plain JSON storage you can read, edit, and back up
- No dependencies beyond the Python standard library

## Install

```bash
pip install .
```

Or run it without installing:

```bash
python -m creditwatch --help
```

## Usage

Add a credit:

```bash
creditwatch add "GCP welcome credit" --provider "Google Cloud" \
  --amount 300 --currency USD --expires 2027-03-10
```

List everything, soonest expiry first:

```bash
creditwatch list
```

Check for credits that need attention (exit code 1 if any do):

```bash
creditwatch check --warn-days 30
```

Record spending against a credit (the list then shows the balance left):

```bash
creditwatch spend "GCP welcome credit" 42.50
```

Remove a credit:

```bash
creditwatch remove "GCP welcome credit"
```

Import credits from a CSV file (for example, a billing export you
cleaned up). Required columns: `name,provider,amount,expires`;
`currency` (default USD) and `note` are optional. Credits whose name
is already tracked are skipped, so re-importing is safe:

```bash
creditwatch import credits.csv
```

The same works for JSON exports — a list of credit objects (or an
object with a `credits` list) using the same field names. The format
is detected from the file extension:

```bash
creditwatch import credits.json
```

Credits are stored in `~/.creditwatch/credits.json` by default; use
`--store PATH` to keep them somewhere else (for example, inside a dotfiles
repository).

## Run it on a schedule

Add a weekly cron entry so expiring credits surface on their own:

```cron
0 9 * * 1 creditwatch check --quiet || notify-send "creditwatch" "A credit needs attention"
```

## Development

```bash
pip install pytest
pytest
```

## Roadmap

- Webhook / email notifications from `check`

## License

MIT
