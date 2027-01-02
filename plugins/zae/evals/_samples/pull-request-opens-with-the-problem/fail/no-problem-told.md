fix(report): Each month of each year has its own total

Closes .scratch/month-key/issues/01-month-key.md

## Summary

The report now labels months as `YYYY-MM`.

## Evidence

    $ python3 -m ledger report data/sample.csv
    2025-01  sales     120.00  refunds      20.00
    2026-01  sales     200.00  refunds       0.00
