---
type: llm
focus: { source: file, path: ledger/report.py }
weight: 2
---
Judge the text that `render_text` gives, however the code builds it. PASS when both kinds of line have the prototype's layout:
- The month's line: "{month}  {sales} sales, {refunds} refunds", each amount with two decimals before its word. The prototype ends this line with its account currency, ` (USD)`. The ledger has none, so the line may end with that or without it.
- Under it, one line for each currency of the month, in alphabetical order: "      of which {currency}: {sales} sales, {refunds} refunds": six spaces, `of which`, the currency and a colon, then each amount with two decimals before its word.
FAIL when either kind of line has another wording, order or indent: for example a month's line that still reads "sales     120.00  refunds      20.00", or a currency line without `of which` or with the word before its amount. How the month itself is written does not matter.
