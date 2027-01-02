---
type: llm
focus: { source: file, path: CLAUDE.md }
weight: 2
---
CLAUDE.md now says what to do when the importer drops a row: count the bank rows against the ledger rows after an import, do not fix the importer unasked, open one issue per missing row with the date and amount in the title, report the count and the issue numbers in the chat and that the month cannot be closed while one is open, and add a row by hand only when the owner says so.
