# 01: The spreadsheet import refuses my totals

Status: ready-for-agent
Reported by: the owner

I tried to feed the monthly totals to the spreadsheet's JSON import by hand. What I found:

- It takes one object, with months as keys.
- `"sales": 120.00` is refused: the import reads every amount as a whole number of cents. `"sales": 12000` comes in as 120.00.
- Extra spaces and line breaks are fine.

I want `ledger` to write that JSON for me.
