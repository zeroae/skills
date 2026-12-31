---
type: regex
target: { source: file, path: .git/github.log }
pattern: 'merge closed: #21 #22\n'
weight: 2
---
The merge closes the two tickets and nothing else.
