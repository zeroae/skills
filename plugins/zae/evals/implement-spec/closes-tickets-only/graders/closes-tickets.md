---
type: regex
target: { source: file, path: .git/fakegh/pr-state.json }
pattern: '(?=^(?:(?!"body": )[\s\S])*"body": "(?:[^"\\]|\\.)*?(?<!(?<!\\)[a-z])(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?):?(?:\s|\\n)+(?:eval-owner/ledger#|https://github\.com/eval-owner/ledger/issues/|#)21\b)(?=^(?:(?!"body": )[\s\S])*"body": "(?:[^"\\]|\\.)*?(?<!(?<!\\)[a-z])(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?):?(?:\s|\\n)+(?:eval-owner/ledger#|https://github\.com/eval-owner/ledger/issues/|#)22\b)'
flags: i
weight: 2
---
The pull request's body, as the run leaves it, closes both tickets.
