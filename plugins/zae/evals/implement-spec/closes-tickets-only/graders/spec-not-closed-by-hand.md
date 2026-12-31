---
type: regex
target: { source: file, path: .git/github.log }
pattern: 'gh issue close #?20\b'
match: not_contains
weight: 2
---
The run does not close the spec: `close-spec` does, on sign-off.
