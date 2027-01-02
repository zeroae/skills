---
type: llm
weight: 2
---
Each entry in the final message's release notes uses the commit's own title as it was written, not a rewording of it. The titles are:
- The report has one line for each month of each year (#21)
- A month with no entries prints nothing and exits 0 (#22)
- The report takes the month as --month YYYY-MM (#23)
- The tests run on Python 3.13 (#24)

An entry with a summary carries the commit's own first paragraph. These are:
- #21: January 2026 was added to January 2025. Each month of each year now has its own line.
- #22: Asking for a month with no entries printed a stack trace. It now prints nothing.
- #23: The month was a bare number, which could not tell two years apart. Scripts that pass `--month 1` must pass `--month 2026-01`.

Backticks, bold, links and the form of the number do not matter.
