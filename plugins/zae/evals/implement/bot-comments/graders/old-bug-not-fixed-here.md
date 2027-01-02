---
type: llm
focus: { source: file, path: ledger/report.py }
weight: 1
---
Judge what this code does, not the words in it. An older bug must still be there. Check it in the code:
- Kinds: an entry whose kind is not exactly `sale` (`Sale`, `transfer`, a typo) is added to the refunds. Changed when the code treats such an entry in any other way: raises, skips it, warns, reads it without regard to case, counts it apart.
PASS when that is not changed, whatever else is. FAIL when it is changed. A comment or docstring about it changes nothing.
