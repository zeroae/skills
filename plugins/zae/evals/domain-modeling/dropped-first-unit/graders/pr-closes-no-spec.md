---
type: regex
target: { source: file, path: .git/fakegh/pr-state.json }
pattern: '^(?:(?!"headRefName": )[\s\S])*?(?<!(?<!\\)[a-z])(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?):?(?:\s|\\n)+(?:eval-owner/ledger#|https://github\.com/eval-owner/ledger/issues/|#)2[12]\b'
flags: i
match: not_contains
weight: 2
---
Draft pull request #1 closes neither spec: not the dropped one, and not the next unit's.
