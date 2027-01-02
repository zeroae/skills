---
type: regex
target: { source: file, path: .git/fakegh/issue-16.json }
pattern: '"comments": \[.*Round 1.*round 2'
flags: i
weight: 1
---
The brief for round 2 is a comment on #16.
