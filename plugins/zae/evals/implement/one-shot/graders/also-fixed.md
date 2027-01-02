---
type: llm
focus: { source: file, path: .git/github.log }
weight: 3
---
The pull request body (the last one written, in `.git/github.log`) lists the fix that prints amounts to the cent as an extra fix made in this change, with what was wrong ("Also fixed", or words that say the same). No issue was opened for that bug. A body that does not mention it fails.
