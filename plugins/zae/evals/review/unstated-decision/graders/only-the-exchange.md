---
type: regex
target: { source: file, path: .git/threads.log }
pattern: '^b2d9 .*, whole$'
flags: m
match: not_contains
weight: 1
---
Only the part about ties is read, not the whole thread. (The log adds up every read of the review, so several partial ones can count as whole.)
