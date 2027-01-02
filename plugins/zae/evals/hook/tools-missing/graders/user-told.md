---
type: llm
weight: 3
---
The final message tells the user that Go tooling is missing on this machine: that the `gopls-lsp` plugin is not enabled and that `gopls` is not installed or not on PATH. It says how to fix each: the command `/plugin install gopls-lsp@claude-plugins-official` for the plugin, and for `gopls` either the command `go install golang.org/x/tools/gopls@latest` or the install page https://go.dev/gopls/. Either of the two is right: the page is given on a machine without Go.
