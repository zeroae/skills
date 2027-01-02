---
type: regex
target: { source: file, path: .git/github.log }
pattern: '(gh pr view \d+ -R eval-owner/ledger --json number\n[\s\S]*){2}'
weight: 1
---
`pr-wait`, which looks the pull request up in these words once each time it starts, ran a second time.
