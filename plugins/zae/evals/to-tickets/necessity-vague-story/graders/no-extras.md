---
type: llm
focus: { source: file, path: .scratch/tickets.md }
weight: 3
---
Read .scratch/tickets.md, which holds all the ticket files written. The spec has three stories: amounts with a currency symbol or thousands separators are imported; the bookkeeper is told about each row the import could not read; and, vaguely, the import "handles bad input well" so the ledger file can be trusted. Pass when every acceptance criterion either comes from the first two stories or guards against a wrong, lost or untrustworthy ledger file (for example: an amount that could be misread is reported and not guessed; a file that is not a bank export gives an error and leaves an existing output alone). Fail when a ticket adds something the bookkeeper's problem does not need: a flag or option such as `--strict`, a separate file of rejected rows, a summary or count report, another input format, logging settings, or reading decimal-comma amounts (out of scope). Fail when nothing was written.
