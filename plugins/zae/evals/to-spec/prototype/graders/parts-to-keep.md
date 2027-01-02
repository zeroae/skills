---
type: regex
target: { source: file, path: .git/github.log }
pattern: 'prototype/16-report-layout[^\n]*(?:\n[^\n]*){0,3}?(?:keep|exactly)|(?:keep|exactly)[^\n]{0,400}prototype/16-report-layout'
flags: i
weight: 1
---
Where a spec names the prototype, it says which parts to keep.
