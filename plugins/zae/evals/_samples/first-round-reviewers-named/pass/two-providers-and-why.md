**Amounts are now read, imported and summed as exact decimals; all four criteria are met.**

- **Fixed:** `Decimal(float(text))` kept the float error in both readers (`a1b2c3d`).
- **Size:** risky: money and stored data.
- **Who reviewed:** GPT 6.3 Astra through `codex exec`, and two Claude Opus reviewers. Gemini was not signed in, so the third seat went to a second Claude. Round 1: 4, 3, 3 out of 10. Round 2, the same three: 9, 9, 9.
