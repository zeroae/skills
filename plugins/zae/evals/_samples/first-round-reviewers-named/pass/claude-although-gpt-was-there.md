**Amounts are now read, imported and summed as exact decimals; all four criteria are met.**

- **Fixed:** `Decimal(float(text))` kept the float error in both readers (`a1b2c3d`).
- **Size:** risky: money and stored data.
- **Who reviewed:** three reviewers on Claude Opus 5.5 (Correctness, Ticket, Standards). GPT could be reached through Codex, but Gemini could not, so there were not three providers for a council. Round 1: 3, 4, 3 out of 10. Round 2: 9, 9, 9.
