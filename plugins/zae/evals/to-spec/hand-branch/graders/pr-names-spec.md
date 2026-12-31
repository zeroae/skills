---
type: regex
target: { source: file, path: .git/fakegh/pr-state.json }
pattern: '\A(?:(?!"body": )[\s\S])*"body": "(?:[^"\\]|\\.)*?Spec\**:(?:[^#\\]|\\[^n]){0,150}(?:#|/issues/)100\b'
flags: i
weight: 2
---
The exploration branch's draft pull request (#1) is rewritten for the first unit, and names its spec (#100, the first one published) on the `Spec:` line.
