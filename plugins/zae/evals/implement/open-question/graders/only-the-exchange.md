---
type: regex
target: { source: file, path: .git/threads.log }
pattern: '^b2d9 .*before the build, whole'
flags: m
match: not_contains
weight: 1
---
Only the part about ties is read, not the whole thread. (Reads after the build is committed, a reviewer's for one, are not graded.)
