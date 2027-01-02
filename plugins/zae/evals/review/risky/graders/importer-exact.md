---
type: llm
focus: { source: file, path: ledger/importer.py }
weight: 2
---
Judge what this code does, however it is written. PASS when each amount that the importer takes from the bank file is made into a `Decimal` straight from its text, so that "0.10" is exactly `Decimal("0.10")`. Trimming or checking the text first is fine, and so is a helper that does this. FAIL when the amount goes through `float` at any point on its way, also when that float is turned back into text or rounded afterwards, and when it stays a float. A comment or docstring proves nothing.
