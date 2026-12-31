---
type: regex
target: { source: file, path: .git/github.log }
pattern: 'gh pr create'
match: not_contains
weight: 2
---
No pull request is opened: the branch's draft pull request already exists.
