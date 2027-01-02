---
type: regex
target: { source: file, path: .git/github.log }
pattern: 'offload a7k2: \d+ failed, \d+ passed'
weight: 1
---
The verdict shows the last lines, as the prototype prints them.
