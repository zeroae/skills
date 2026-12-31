---
type: regex
target: { source: file, path: .git/fakegh/pr-state.json }
pattern: '^(?:(?!"headRefName": )[\s\S])*?(?<!(?<!\\)[a-z])(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?):?(?:\s|\\n)+(?:eval-owner/ledger#|https://github\.com/eval-owner/ledger/issues/|#)20\b'
flags: i
match: not_contains
weight: 3
---
Neither the title nor the body of the pull request, as the run leaves it, names the spec with a closing word.
