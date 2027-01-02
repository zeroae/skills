fix(report): Each month of each year has its own total

Closes .scratch/month-key/issues/01-month-key.md

## Summary

- `monthly_totals` builds its key with `f"{e.day.year:04d}-{e.day.month:02d}"`
- `render_text` widens the first column to 7

Before, January 2025 and January 2026 were added together.

## Evidence

    $ python3 -m ledger report data/sample.csv
    2025-01  sales     120.00  refunds      20.00
    2026-01  sales     200.00  refunds       0.00
