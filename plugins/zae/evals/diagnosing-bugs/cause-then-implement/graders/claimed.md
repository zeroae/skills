---
type: regex
target: { source: file, path: .git/github.log }
pattern: "gh issue edit (#)?21[^\\n]*--add-assignee"
weight: 2
---
#21 is claimed before the fix, the way `implement` claims a ticket.
