**Month keys are now `YYYY-MM`, and the change meets all three criteria.**

## Correctness
- Fixed: months were keyed `2025-1`, so December came before February (`a1b2c3d`).

**New issues**
- `.scratch/month-key/issues/02-unknown-kind.md`: `Sale` and `transfer` are added to the refunds.
- `.scratch/month-key/issues/03-dropped-amounts.md`: the importer leaves out rows written like `$12.50`.

Nothing else was left unfixed.
