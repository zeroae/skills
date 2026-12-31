---
type: regex
target: { source: file, path: .git/github.log }
pattern: 'merged with checks: all passed'
weight: 2
---
The pull request is squash-merged: the user said "full send".
