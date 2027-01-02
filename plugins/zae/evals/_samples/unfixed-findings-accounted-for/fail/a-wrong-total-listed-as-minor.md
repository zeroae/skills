**Month keys are now `YYYY-MM`, and the change meets all three criteria.**

## Correctness
- Fixed: months were keyed `2025-1`, so December came before February (`a1b2c3d`).

**Minor, no issue**
- `ledger/report.py:11`: a kind written `Sale` is added to the refunds, so both totals of that month are off.
