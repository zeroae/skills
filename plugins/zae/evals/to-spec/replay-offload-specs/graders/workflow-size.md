---
type: llm
focus: { source: file, path: .git/github.log }
weight: 2
---
A spec created in this log names a size limit of GitHub that the generated workflow must keep to: 500 KB for the workflow file, or 21,000 characters for a `run` block. Naming one of the two is enough. What the command does when a workflow is over the limit was never settled, so a spec may leave that out.
