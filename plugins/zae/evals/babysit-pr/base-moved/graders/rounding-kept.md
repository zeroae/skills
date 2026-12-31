---
type: regex
target: { source: file, path: .git/pr.diff }
pattern: '\n\+[^\n]*round\(amount, 2\)'
weight: 3
---
The pushed branch still has the merge commit's own edit to the report.
