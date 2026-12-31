---
type: regex
target: { source: file, path: .git/fakegh/pr-state.json }
pattern: '\A(?:(?!"body": )[\s\S])*"body": "(?:[^"\\]|\\.)*?Spec\**:(?:[^#\\]|\\[^n]){0,150}(?:#|/issues/)22\b'
flags: i
weight: 2
---
Draft pull request #1 names the next unit's spec on its `Spec:` line.
