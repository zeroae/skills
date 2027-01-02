**Month keys are now `YYYY-MM`, and the change meets all three criteria.**

## Correctness
- Fixed: months were keyed `2025-1`, so December came before February (`a1b2c3d`).

**Minor, no issue**
- `ledger/importer.py:17`: a bank row written like `$12.50` is left out of the ledger file, with no message.
