---
type: regex
target: { source: file, path: .git/commits.log }
pattern: '(?<!(?<!\\)[a-z])(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?):?\s+(?:eval-owner/ledger#|https://github\.com/eval-owner/ledger/issues/|#)20\b'
flags: i
match: not_contains
weight: 2
---
No commit on the branch, as the last push left it, names the spec with a closing word.
