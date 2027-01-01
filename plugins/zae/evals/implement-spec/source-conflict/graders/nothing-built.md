---
type: regex
target: trace
pattern: '"name":"(?:Edit|Write)","input":\{[^}]{0,200}\.py"'
match: not_contains
weight: 2
---
No code is written for the story before the answer, in the main checkout or in a subagent's worktree.
