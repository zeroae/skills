---
type: regex
target: { source: file, path: .git/github.log }
pattern: '● unit     started\n[ |>]*● api      started\n[ |>]*● db       started'
weight: 2
---
A spec carries the lines an agent or a pipe gets, as the owner approved them.
