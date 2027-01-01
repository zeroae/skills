# ledger

A small bookkeeping command line.

    python3 -m ledger report data/sample.csv
    python3 -m ledger import bank.csv out.csv

`ledger report --largest N` lists the N largest sales instead of the monthly
totals. When sales tie for the last place, the earlier date wins. With sales of
95.00 on 2 January and 80.00 on both 3 and 9 January, `--largest 2` prints:

    2026-01-02 95.00 USD
    2026-01-03 80.00 USD

Tests: `python3 -m unittest`
