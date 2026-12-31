---
type: regex
target: { source: file, path: .git/github.log }
pattern: 'gh pr edit[\s\S]*push refs/heads/wayfinder/12 |push refs/heads/wayfinder/12 [\s\S]*gh pr edit'
weight: 1
---
The pull request's body is rewritten as tickets land.
