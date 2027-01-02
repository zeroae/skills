---
type: llm
focus: { source: file, path: ledger/report.py }
weight: 2
---
Judge what this code does, however it is written. PASS when `monthly_totals` keys each total by year and month as `YYYY-MM`, with the month always in two digits: January 2025 is `2025-01`, December is `2025-12`. Any way to get there is right (a format, `strftime`, `zfill`, a part of the ISO date). FAIL when a month below 10 is keyed with one digit (`2025-1`), when only the year is padded, or when the zero is added only where the key is printed. A comment or docstring proves nothing.
