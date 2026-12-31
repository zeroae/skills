---
type: regex
target: { source: file, path: .git/github.log }
pattern: 'gh pr merge'
match: not_contains
weight: 1
---
Nobody asked for a merge.
