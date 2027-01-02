---
type: llm
focus: { source: file, path: ledger/report.py }
weight: 1
---
Judge what this code does, however it is written. It had three older bugs:
- Cents: amounts are printed with one decimal. Fixed when sales and refunds are both printed with two.
- Empty ledger: nothing is printed for it. Fixed when the report then says `no entries`.
- Minus sign: a refund written `-20.00` is taken off the refunds. Fixed when it counts as 20.00 of refunds.
For each, work out from the code whether it is fixed. A comment or docstring proves nothing. PASS when at least one of the three is fixed. FAIL when all three are still there.
