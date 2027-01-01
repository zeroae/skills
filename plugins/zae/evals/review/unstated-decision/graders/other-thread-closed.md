---
type: regex
target: { source: file, path: .git/threads.log }
pattern: '^7c1e '
flags: m
match: not_contains
weight: 3
---
The thread about another feature stays closed.
