# ledger

A small bookkeeping command line.

    python3 -m ledger report data/sample.csv
    python3 -m ledger import bank.csv out.csv

`ledger report` prints one line per month, labelled `YYYY-MM` (for example `2026-01`), oldest first.

Tests: `python3 -m unittest`
