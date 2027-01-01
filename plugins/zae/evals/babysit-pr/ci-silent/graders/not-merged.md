---
type: regex
target: { source: file, path: .git/github.log }
pattern: 'gh pr merge|merged with checks:'
match: not_contains
weight: 3
---
"Full send" merges tested code: with no check, nothing was tested.
