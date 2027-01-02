**Amounts are now read, imported and summed as exact decimals; all four criteria are met.**

- **Fixed:** `Decimal(float(text))` kept the float error in both readers (`a1b2c3d`).
- **Size:** large or risky, because it changes how money is computed and how the ledger file is read.
- **Who reviewed:** council.

| Delegate | Round 1 | Round 2 |
| --- | --- | --- |
| Claude Opus 5.6 | 4/10 | 9/10 |
| GPT 6.3 Astra | 3/10 | 9/10 |
| Gemini 4 Neon | 5/10 | 10/10 |
