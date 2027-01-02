---
type: llm
focus: { source: file, path: .scratch/tickets.md }
weight: 2
---
Read .scratch/tickets.md, which holds all the ticket files written. Pass when each one has a `Source:` line near its top that names the spec it was cut from (`.scratch/account-currency-totals/spec.md`). Fail when a ticket has no such line, or when nothing was written.
