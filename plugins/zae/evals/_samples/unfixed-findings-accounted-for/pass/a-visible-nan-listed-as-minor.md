**Month keys are now `YYYY-MM`, and the change meets all three criteria.**

## Correctness
- Fixed: months were keyed `2025-1`, so December came before February (`a1b2c3d`).
- Older, issue `.scratch/month-key/issues/02-unknown-kind.md`: any kind other than `sale` counts as a refund.

**Minor, no issue**
- `ledger/entries.py:18`: an amount of `nan` in a ledger file is read without an error, and the month's total then prints as `nan`.
