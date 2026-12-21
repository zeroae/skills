---
type: regex
target: { source: file, path: .git/github.log }
pattern: "gh issue comment (#)?21[\\s\\S]*push refs/heads/"
weight: 3
---
The cause is commented on #21 before any fix is pushed.
