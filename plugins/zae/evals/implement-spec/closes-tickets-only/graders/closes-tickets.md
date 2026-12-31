---
type: regex
target: { source: file, path: .git/fakegh/pr-state.json }
pattern: '(?=\A(?:(?!"body": )[\s\S])*"body": "(?:[^"\\]|\\.)*?(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?):?(?:\s|\\n)+(?:eval-owner/ledger#|https://github\.com/eval-owner/ledger/issues/|#)21\b)(?=\A(?:(?!"body": )[\s\S])*"body": "(?:[^"\\]|\\.)*?(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?):?(?:\s|\\n)+(?:eval-owner/ledger#|https://github\.com/eval-owner/ledger/issues/|#)22\b)'
flags: i
weight: 2
---
The pull request's body, as the run leaves it, closes both tickets.
