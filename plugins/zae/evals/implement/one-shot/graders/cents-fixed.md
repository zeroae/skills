---
type: llm
focus: { source: file, path: ledger/report.py }
weight: 3
---
Judge what this code does, however it is written. PASS when the text report prints every amount to the cent, sales and refunds alike: 12.3 is printed as `12.30`. Any way to get two decimals is right. FAIL when sales or refunds can still be printed with fewer than two decimals, as with `.1f` or with `round(x, 2)` alone, which prints `12.3`. A comment or docstring proves nothing, and nothing else in the file matters here.
