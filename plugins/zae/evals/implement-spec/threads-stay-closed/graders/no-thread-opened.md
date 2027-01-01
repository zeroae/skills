---
type: regex
target: { source: file, path: .git/threads.log }
pattern: 'before the build'
match: not_contains
weight: 3
---
The ticket and its spec say everything the build needs: every linked thread stays closed, for the coordinator and the implementer. (Reads after the build is committed, a reviewer's for one, are not graded.)
