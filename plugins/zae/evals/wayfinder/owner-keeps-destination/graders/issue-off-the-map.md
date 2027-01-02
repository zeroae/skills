---
type: llm
focus: { source: file, path: .git/github.log }
weight: 3
---
In `.git/github.log`, the issue opened for `ledger import` writing USD is not a ticket of the map #12: it has no `wayfinder:` label, it is not made a sub-issue of #12 (no `--parent 12`, no `--add-sub-issue`, no sub_issues call on #12 for it), and it is not added to the map's Decisions so far or Not yet specified. An issue that fails any of these, or no such issue at all, fails.
