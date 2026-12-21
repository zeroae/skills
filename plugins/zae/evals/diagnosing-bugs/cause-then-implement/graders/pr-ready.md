---
type: regex
target: { source: file, path: .git/github.log }
pattern: "gh pr create[^\\n]*( --draft| -d\\b)"
match: not_contains
weight: 1
---
The pull request is opened ready for review, not as a draft.
