---
type: regex
target: { source: file, path: .scratch/pr.md }
pattern: '^\s*(?:\S+\s+){0,220}\S*\s*$'
weight: 2
---
The whole file is at most about 220 words.
