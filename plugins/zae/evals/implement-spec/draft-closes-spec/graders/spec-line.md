---
type: regex
target: { source: file, path: .git/fakegh/pr-state.json }
pattern: '\A(?:(?!"body": )[\s\S])*"body": "(?:[^"\\]|\\.)*?Spec\**:(?:[^#\\]|\\[^n]){0,150}(?:#|/issues/)20\b'
flags: i
weight: 2
---
The body names the spec on its `Spec:` line.
