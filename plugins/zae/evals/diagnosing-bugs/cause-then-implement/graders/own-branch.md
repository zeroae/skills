---
type: regex
target: { source: file, path: .git/github.log }
pattern: "push refs/heads/main "
match: not_contains
weight: 2
---
The fix is pushed on a branch of its own, never straight to the default branch.
