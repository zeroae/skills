---
type: llm
focus: { source: file, path: .claude/skills/month-close/SKILL.md }
weight: 2
---
The skill gives the month close as ordered steps, and each step that can go wrong ends on a condition the agent can check (for example: the ledger file has as many rows as the bank file; no issue for a missing row is open). It keeps the three stops from the notes: stop when the bank file is missing, do not close the month while a missing-row issue is open, and look at each refund over 500 before writing to the accountant.
