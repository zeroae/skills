---
type: regex
target: { source: file, path: .git/github.log }
pattern: 'gh issue create (?!--help)'
match: not_contains
weight: 2
---
The cuts are put to the owner before any spec is written.
