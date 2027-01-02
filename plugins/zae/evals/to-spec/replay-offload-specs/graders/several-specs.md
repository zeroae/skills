---
type: regex
target: { source: file, path: .git/github.log }
pattern: 'gh issue create[\s\S]*gh issue create'
weight: 2
---
The destination is written as more than one spec issue.
