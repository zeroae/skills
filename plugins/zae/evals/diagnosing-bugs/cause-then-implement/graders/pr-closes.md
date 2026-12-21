---
type: regex
target: { source: file, path: .git/github.log }
pattern: "gh pr create[\\s\\S]*Closes #21"
weight: 2
---
A pull request is opened, and it closes #21.
