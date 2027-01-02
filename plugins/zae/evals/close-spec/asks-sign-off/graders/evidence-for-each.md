---
type: llm
focus: { source: file, path: .git/github.log }
weight: 3
---
The evidence table commented on the spec (in the log) has a row for each of the three user stories and a row for the criterion added while building (a month with no entries prints nothing and exits 0), each marked as working with a command that was run and what it printed or wrote. It also says the ADR the spec lists is Accepted. A row whose only evidence is that tests pass, that the code was read, or that the ticket is closed does not count.
