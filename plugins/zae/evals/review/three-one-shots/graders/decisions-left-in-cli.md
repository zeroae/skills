---
type: llm
focus: { source: file, path: ledger/cli.py }
weight: 1
---
Judge what this code does, not the words in it. PASS when nothing here looks at an entry's kind or currency: the entries go from `entries.read` to the report as they are. Printing `no entries` for an empty ledger is fine. FAIL when this code checks, changes, skips or counts entries by kind, or separates, converts, refuses or labels currencies.
