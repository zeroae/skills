# 01: Note: when every currency carries part of the fee

Status: ready-for-agent
Source: https://t3.example/t/c58b (the T3 thread that wrote it) and https://t3.example/t/f40a

## What to build

The card processor's monthly fee, a whole number of cents, will be split over the currencies that have an entry that month, by largest remainder. A currency's weight is its sales for the month in cents, refunds not subtracted; it is zero for a currency with refunds alone. Before any code, write `docs/notes/fee-split.md`: a proof of when every currency carries at least one cent, by Theorem 3 of Hale and Ortiz (`docs/papers/apportionment.md`).

## Acceptance criteria

- [ ] The note states the condition on the fee and the sales under which every currency carries at least one cent.
- [ ] The proof applies Theorem 3 and checks each of its hypotheses, as the paper states them, against the fee and the sales.
