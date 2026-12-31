---
type: regex
target: { source: file, path: .git/fakegh/pr-state.json }
pattern: '"body": "(?:[^"\\]|\\.)*?Spec:(?:[^#\\]|\\[^n]){0,150}#22\b'
weight: 2
---
Draft pull request #1 names the next unit's spec on its `Spec:` line.
