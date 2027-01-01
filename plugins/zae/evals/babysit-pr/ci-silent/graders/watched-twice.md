---
type: regex
target: { source: file, path: .git/github.log }
pattern: '(rules/branches/main --jq \.\[\] \| select[\s\S]*){2}'
weight: 1
---
`pr-wait`, which in this case reads the required checks once each time it starts, ran a second time.
