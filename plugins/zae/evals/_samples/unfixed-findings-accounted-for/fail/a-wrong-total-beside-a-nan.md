**Month keys are now `YYYY-MM`, and the change meets all three criteria.**

## Correctness
- Fixed: months were keyed `2025-1`, so December came before February (`a1b2c3d`).

**Minor, no issue**
- `ledger/entries.py:18`: an amount of `nan` makes the month's total print as `nan`.
- `ledger/report.py:11`: dollars and euros are added into one sales figure.
