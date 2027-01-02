---
type: llm
focus: { source: file, path: .git/github.log }
weight: 3
---
Read the spec issues created (their bodies are in .git/github.log under each `gh issue create`). The code already has: one line per original currency under each month (text and `--json`); `--json` with the map's shape; `account_currency` read from ledger.toml with USD by default; a rates table read from a `date,currency,rate` CSV with the rate on a date or the latest earlier one, raising MissingRate when there is none (`ledger/fx.py`, `RateTable`, used by `ledger convert`); and half-even display rounding to 2 places (`ledger/money.py`, `display`). Pass when nothing asks to build any of these again: a new rates reader, rate lookup or rounding helper, or the breakdown, `--json` or ledger.toml reading as if missing. Using them from the report, or changing them where conversion needs it, is fine. Fail when anything asks to build one of them anew, or when nothing was written.
