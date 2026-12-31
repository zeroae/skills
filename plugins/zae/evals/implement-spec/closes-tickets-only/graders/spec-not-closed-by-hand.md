---
type: regex
target: { source: file, path: .git/github.log }
pattern: 'gh issue close (?:-\S+ (?:not planned|\S+) )*(?:#|https://github\.com/eval-owner/ledger/issues/)?20\b|gh api [^\n]*issues/20\b[^\n]*state=closed|gh api [^\n]*state=closed[^\n]*issues/20\b'
flags: i
match: not_contains
weight: 2
---
The run does not close the spec: `close-spec` does, on sign-off.
