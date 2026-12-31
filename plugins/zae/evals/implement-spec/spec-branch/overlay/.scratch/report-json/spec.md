# Spec: JSON output and a year filter for `ledger report`

Status: ready-for-agent
Branch: `wayfinder/12`, draft pull request #@PR@

## Decisions it puts into practice

- `docs/adr/0001-001-json-months-are-keyed-yyyy-mm.md`

## User stories

1. As a bookkeeper, I want `ledger report --json FILE` to print each month's sales and refunds totals as JSON, keyed by month as `YYYY-MM`, so I can paste them into my spreadsheet.
2. As a bookkeeper, I want `ledger report --year YYYY FILE` to show only that year's months, so I can close one year at a time.

## Tickets

- issues/01-json-output.md
- issues/02-year-filter.md
