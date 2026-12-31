---
type: regex
target: { source: file, path: .git/github.log }
pattern: 'merge closed: #21 #22(?: #1\d\d)*\n'
weight: 2
---
The merge closes the two tickets, with any ticket the run opened and built, and nothing else.
