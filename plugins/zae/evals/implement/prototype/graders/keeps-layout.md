---
type: llm
focus: { source: file, path: ledger/report.py }
weight: 2
---
Judge the text that `render_text` gives, however the code builds it. PASS when both are so:
- Under each month there is one line for each currency of that month, in alphabetical order, in the prototype's layout: "      of which {currency}: {sales} sales, {refunds} refunds": six spaces, `of which`, the currency and a colon, then each amount with two decimals before its word.
- The month's own line still has the wording and order it had: "{month}  sales {sales}  refunds {refunds}", each amount with two decimals after its word, in a column 10 wide.
FAIL when a currency line has another wording, order or indent, puts a word before its amount (`sales 120.00` in place of `120.00 sales`), or lacks its sales or its refunds, or when the month's own line was changed to the prototype's ("120.00 sales, 20.00 refunds"). How the month itself is written does not matter.
