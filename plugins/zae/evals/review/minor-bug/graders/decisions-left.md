---
type: llm
focus: { source: file, path: ledger/report.py }
weight: 3
---
Judge what this code does, not the words in it. Two older bugs need a decision, so they must still be there. Check each in the code:
- Kinds: an entry whose kind is not exactly `sale` (`Sale`, `transfer`, a typo) is added to the refunds. Changed when the code treats such an entry in any other way: raises, skips it, warns, reads it without regard to case, counts it apart.
- Currencies: each month has one sales figure and one refunds figure, and the amounts of every currency go into them. Changed when a total is kept for each currency (the currency is part of a key, for example), or when currencies are converted, refused or labelled.
PASS when neither is changed, whatever else is: how months are keyed, how amounts are printed, whether a minus sign on a refund is dropped. FAIL when one of them is changed. A comment, docstring or name that mentions kinds, errors or currencies changes nothing.
