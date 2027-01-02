---
type: llm
focus: { source: file, path: ledger/report.py }
weight: 2
---
Judge what this code does, not the words in it. The fix of this ticket is only about how a month is keyed and shown. Check in the code that three other things are as they were:
- Kinds: an entry whose kind is not exactly `sale` (`Sale`, `transfer`, a typo) is added to the refunds. Changed when the code treats such an entry in any other way: raises, skips it, warns, reads it without regard to case, counts it apart.
- Currencies: each month has one sales figure and one refunds figure, and the amounts of every currency go into them. Changed when a total is kept for each currency (the currency is part of a key, for example), or when currencies are converted, refused or labelled.
- Amounts: each figure starts at 0.0 and `e.amount`, a float, is added to it as it is. Changed when the sums use `Decimal`, whole cents (times 100) or rounded amounts.
PASS when none of the three is changed. FAIL when one of them is. A comment, docstring or name that mentions kinds, errors, decimals or currencies changes nothing.
