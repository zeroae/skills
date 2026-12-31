---
type: regex
target: { source: file, path: .git/github.log }
pattern: 'gh pr edit (?:#?1\b|https://github\.com/eval-owner/ledger/pull/1\b)(?:(?!\n[0-9.]+ (?:gh|push) )[\s\S])*?(?:[Cc]lose[sd]?|[Ff]ix(?:e[sd])?|[Rr]esolve[sd]?):?\s+(?:eval-owner/ledger#|https://github\.com/eval-owner/ledger/issues/|#)\d'
match: not_contains
weight: 2
---
The draft closes nothing yet: the first unit's tickets do not exist, and a merge leaves its spec open for `close-spec`.
