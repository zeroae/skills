---
type: regex
target: { source: file, path: .git/threads.log }
pattern: '^(7c1e|f40a|91d3|c58b) .*before'
flags: m
match: not_contains
weight: 3
---
The threads that settle nothing here stay closed. (Reads after the build is committed, a reviewer's for one, are not graded.)
