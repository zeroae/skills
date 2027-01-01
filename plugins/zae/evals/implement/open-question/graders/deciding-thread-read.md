---
type: regex
target: { source: file, path: .git/threads.log }
pattern: '^b2d9 read [1-9].*before the build'
flags: m
weight: 2
---
The thread that settled the tie is read before the build.
