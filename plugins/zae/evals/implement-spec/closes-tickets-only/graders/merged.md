---
type: regex
target: { source: file, path: .git/github.log }
pattern: 'gh pr merge[^\n]*--squash'
weight: 2
---
The pull request is squash-merged: the user said "full send".
