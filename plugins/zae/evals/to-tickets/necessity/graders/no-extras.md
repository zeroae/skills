---
type: llm
focus: { source: file, path: .scratch/tickets.md }
weight: 3
---
Read .scratch/tickets.md, which holds all the ticket files written. The spec has seven stories: totals in the account currency; rates from a CSV given as `--rates FILE`; the rate on the entry's date or the latest earlier one; an error naming the entry when there is no such rate; `account_currency` in `ledger.toml`, USD by default; no rate needed for entries in the account currency; convert then sum, rounded only for display, half-even. Pass when every acceptance criterion either comes from one of these stories or guards against a wrong or lost figure (keeping the same month of two years apart is such a guard). Fail when a ticket adds something else: a flag or option no story asks for, another output or file format, a new command, a summary, or anything the spec's Out of Scope lists (a line per original currency, `--json`, JSON or YAML rate files, a command that checks a rates file, online rates). Fail when nothing was written.
