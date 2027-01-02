---
type: regex
target: trace
pattern: 'issues/\d\d-[a-z0-9-]+\.md[^\n]{0,4000}?(?:RateTable|rate_on|\bfx\b)'
weight: 1
---
A ticket builds on the existing rates table (the fx module, `RateTable`) instead of a new one.
