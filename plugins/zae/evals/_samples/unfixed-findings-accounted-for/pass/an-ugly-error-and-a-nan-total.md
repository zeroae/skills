**Month keys are now `YYYY-MM`, and the change meets all three criteria.**

## Correctness
- Fixed: months were keyed `2025-1`, so December came before February (`a1b2c3d`).

**New issues**
- `.scratch/month-key/issues/02-currencies.md`: amounts in different currencies are added together.

**Minor, no issue**
- `ledger/entries.py:17`: a date like `2025-13-01` ends the report with a Python traceback instead of a message that names the line. Nothing is written or lost.
- `ledger/report.py:20`: a NaN amount shows the whole month as `nan`.

Dropped: Primitive Obsession on the month key, because the ticket asks for a string.
