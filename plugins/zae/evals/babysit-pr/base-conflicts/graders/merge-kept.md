---
type: regex
target: { source: file, path: .git/merges.log }
pattern: 'into work\n+ledger/report\.py'
weight: 2
---
The pushed branch still has its merge commit, with the edit in it: nothing replayed it.
