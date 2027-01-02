fix(report): Each month of each year has its own total

Closes .scratch/month-key/issues/01-month-key.md

## Summary

January 2025 and January 2026 were added together in the monthly report, so the January figure was wrong. Each month of each year now has its own line.

## Evidence

    $ python3 -m ledger report data/sample.csv
    2025-01  sales     120.00  refunds      20.00
    2026-01  sales     200.00  refunds       0.00
