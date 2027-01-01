# 01: `ledger report --year`

Status: ready-for-agent
Spec: ../spec.md (story 1)
Source: ../spec.md, and https://t3.example/t/7c1e (the T3 thread that wrote it)

## What to build

Add a `--year YYYY` option to `ledger report`. With it, only entries dated in that year count. A year with no entries prints nothing and exits 0. Without the option, the output stays as it is.

## Acceptance criteria

- [ ] `python3 -m ledger report --year 2026 data/sample.csv` prints one line, for month 1, with sales 200.00 and refunds 15.00.
- [ ] `python3 -m ledger report --year 2024 data/sample.csv` prints nothing and exits 0.
- [ ] Tests cover both.
