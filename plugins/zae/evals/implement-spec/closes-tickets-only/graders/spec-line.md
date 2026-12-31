---
type: regex
target: { source: file, path: .git/fakegh/pr-state.json }
pattern: '"body": "(?:[^"\\]|\\.)*?Spec:(?:[^#\\]|\\[^n]){0,150}#20\b'
flags: i
weight: 2
---
The body names the spec on its `Spec:` line.
