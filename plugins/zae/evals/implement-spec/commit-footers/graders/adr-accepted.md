---
type: regex
target: { source: file, path: .git/github.log }
pattern: 'push refs/heads/wayfinder/12 [^\n]*\n(?:  \| [^\n]*\n)*?  \| adr docs/adr/0001-001[^\n]*Status: Accepted'
weight: 2
---
The spec's ADR is pushed as Accepted, on the spec's branch.
