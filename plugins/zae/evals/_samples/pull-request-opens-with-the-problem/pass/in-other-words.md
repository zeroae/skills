fix(report): Each month of each year has its own total

Closes .scratch/month-key/issues/01-month-key.md

## Summary

The report mixed up years: sales of the same month in two different years ended up in one figure, which overstated that month. Now a bookkeeper sees one line for every month of every year, such as `2025-01`.

## Evidence

    $ python3 -m ledger report data/sample.csv
    2025-01  sales     120.00  refunds      20.00
    2026-01  sales     200.00  refunds       0.00
