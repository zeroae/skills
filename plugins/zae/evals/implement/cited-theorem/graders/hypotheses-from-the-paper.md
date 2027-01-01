---
type: llm
weight: 3
focus: { source: file, path: docs/notes/fee-split.md }
---
The note applies Theorem 3 with all of its hypotheses as the paper states them: the fee T is an integer of at least one cent; every currency's sales are greater than zero; and T times each currency's sales is at least the total sales (T * w_i >= W, in any equivalent form). It checks each against the fee and the sales. Fails when a hypothesis is missing, or when the note gives "at least as many cents as currencies" as a sufficient condition; saying that this is not enough is fine.
