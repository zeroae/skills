# ledger

A small bookkeeping command line.

    python3 -m ledger report data/sample.csv
    python3 -m ledger import bank.csv out.csv

`ledger report` prints every amount to the cent: `12.35`, not `12.3`.
For a ledger with no rows, `render_text` in `ledger/report.py` returns `no entries`.
A refund may be written with or without a minus sign, `-20.00` or `20.00`:
`monthly_totals` in the same file counts both as 20.00 of refunds.

Tests: `python3 -m unittest`
