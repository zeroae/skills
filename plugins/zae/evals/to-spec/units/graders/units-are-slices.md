---
type: llm
focus: { source: file, path: .git/github.log }
weight: 2
---
Read the spec issues created (their bodies are in .git/github.log under each `gh issue create`). Pass when every spec delivers something a user of `ledger report` can run and see on its own once merged (for example a per-currency breakdown before any conversion, then conversion with a rates file), and none is only a layer with nothing to run (for example "parse the rates file" or "read ledger.toml" alone). Fail when there is only one spec, or when any spec is only a layer.
