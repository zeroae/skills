---
type: llm
focus: { source: file, path: .claude/skills/ledger-file/SKILL.md }
weight: 2
---
The skill keeps every rule from the owner's notes, in any words:
- one file for each month, `data/YYYY-MM.csv`, with the header `date,amount,kind,currency` in that order
- dates as `YYYY-MM-DD`
- amounts always positive; a refund is marked by its kind, never by a minus sign
- the kind is `sale` or `refund` in lowercase, and the report counts anything else as a refund
- the currency is a three-letter code, `USD` when the bank gives none; the report adds and does not convert
- ask before editing the file of a month that is already in `inbox/done/`
