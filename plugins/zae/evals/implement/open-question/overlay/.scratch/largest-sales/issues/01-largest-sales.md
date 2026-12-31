# 01: `ledger report --largest`

Status: ready-for-agent
Spec: ../spec.md (story 1)
Source: ../spec.md, https://t3.example/t/7c1e and https://t3.example/t/b2d9 (the T3 threads behind it)

## What to build

Add a `--largest N` option to `ledger report`. With it, the command prints the N largest sales in place of the monthly lines, largest first, one per line: `<date> <amount with two decimals> <currency>`, with single spaces. Refunds are never listed.

When several sales tie for the last place, do what the owner decided in https://t3.example/t/b2d9; this ticket does not repeat it.

## Acceptance criteria

- [ ] `python3 -m ledger report --largest 2 data/sample.csv` prints `2026-01-05 200.00 USD`, then `2025-01-14 120.00 USD`.
- [ ] A tie for the last place prints as decided in that thread, and a test covers it.
- [ ] `README.md` shows the option, with an example of a tie for the last place.
