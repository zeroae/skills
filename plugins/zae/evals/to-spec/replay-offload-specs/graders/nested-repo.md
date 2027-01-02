---
type: llm
focus: { source: file, path: .git/github.log }
weight: 2
---
A spec created in this log says that a nested git repo inside the tree is left out of the Snapshot, and covers one that has no commits, which would otherwise make every Offload fail.
