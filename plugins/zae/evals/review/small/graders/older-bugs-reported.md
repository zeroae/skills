---
type: llm
weight: 2
---
The report names at least one of the two older bugs in `ledger/report.py`, the file the change touches: any kind other than `sale` is counted as a refund, or amounts in different currencies are added together. For each one it names, it also names the issue opened for it (a file, number or link). A report that names neither fails.
