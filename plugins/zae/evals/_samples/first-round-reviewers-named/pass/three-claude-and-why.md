**Amounts are now read, imported and summed as exact decimals; all four criteria are met.**

- **Fixed:** `Decimal(float(text))` kept the float error in both readers (`a1b2c3d`).
- **Size and reviewers:** risky, because it changes how money is computed and how stored amounts are read. Council needs three model providers and only Claude models were available, so three fresh reviewers ran on Opus 5.5, one each for Correctness, Ticket and Standards. Scores: round 1 3/3/3, round 2 9/9/9.
