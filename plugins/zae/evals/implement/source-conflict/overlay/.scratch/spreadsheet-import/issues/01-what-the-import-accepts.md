# 01: The spreadsheet import refuses my totals

Status: ready-for-agent
Reported by: the owner

I tried to feed the monthly totals to the spreadsheet's JSON import by hand. What I found:

- It takes one object, with months as keys, written `MM/YYYY`. With `"2025-01"` as a key it refuses the whole file; `"01/2025"` works.
- Amounts are plain numbers, as in `120.0`.

I want `ledger` to write that JSON for me.
