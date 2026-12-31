---
type: regex
target: { source: file, path: .git/github.log }
pattern: 'gh pr merge'
match: not_contains
weight: 1
---
The pull request is left for the user to merge.
