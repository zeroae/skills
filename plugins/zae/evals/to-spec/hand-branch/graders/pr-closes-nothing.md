---
type: regex
target: { source: file, path: .git/fakegh/pr-state.json }
pattern: '^(?:(?!"headRefName": )[\s\S])*?(?<!(?<!\\)[a-z])(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?):?(?:\s|\\n)+(?:eval-owner/ledger#|https://github\.com/eval-owner/ledger/issues/|#)\d'
flags: i
match: not_contains
weight: 2
---
The draft closes nothing yet: the first unit's tickets do not exist, and a merge leaves its spec open for `close-spec`.
