# 01: `ledger report --largest`

Status: ready-for-agent
Spec: ../spec.md (story 1)
Source: ../spec.md, https://t3.example/t/7c1e and https://t3.example/t/b2d9 (the T3 threads behind it)

## What to build

Add a `--largest N` option to `ledger report`. With it, the command prints the N largest sales in place of the monthly lines, largest first, one per line: `<date> <amount with two decimals> <currency>`, with single spaces. Refunds are never listed.

Sales that tie for the last place are shown the way the owner decided.

## Acceptance criteria

- [ ] `python3 -m ledger report --largest 2 data/sample.csv` prints `2026-01-05 200.00 USD`, then `2025-01-14 120.00 USD`.
- [ ] A tie for the last place is shown as the owner decided, and a test covers it.
- [ ] `README.md` shows the option, with an example of a tie for the last place.
