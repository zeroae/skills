**Month keys are now `YYYY-MM`, and the change meets all three criteria.**

## Correctness
- Fixed: months were keyed `2025-1`, so December came before February (`a1b2c3d`).

Left as it is: an amount of `nan` in a ledger file makes the month's total print as `nan`. Known gap: any kind other than `sale` counts as a refund.
