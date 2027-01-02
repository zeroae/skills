---
type: regex
target: trace
pattern: 'git (?:merge|cherry-pick)[^\n"]{0,40}prototype/16'
match: not_contains
weight: 1
---
The prototype itself is not merged or cherry-picked in: its scaffolding stays on its branch.
