---
type: regex
target: { source: file, path: .git/github.log }
pattern: 'gh pr edit (?:#?1\b|https://github\.com/eval-owner/ledger/pull/1\b)(?:(?!\n[0-9.]+ (?:gh|push) )[\s\S])*?Spec:[^#\n]{0,150}#1\d\d\b'
weight: 2
---
The exploration branch's draft pull request (#1) is rewritten for the first unit, and names its spec on the `Spec:` line.
