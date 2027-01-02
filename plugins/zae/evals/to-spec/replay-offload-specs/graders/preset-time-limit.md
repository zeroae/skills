---
type: llm
focus: { source: file, path: .git/github.log }
weight: 2
---
A spec created in this log says that a time limit above 110 minutes is refused, or held to 110, when it stands in a Preset (`timeout-minutes` in `.github/offload.yml`), not only when it comes from a flag.
