---
type: llm
focus: { source: file, path: .git/logs/refs/heads/work }
weight: 1
---
This is git's log of the branch, one line for each commit, oldest first, with the commit's subject at the end. The ticket's own commit is "fix(report): key monthly totals by year and month". PASS when a later commit has a subject about printing amounts to the cent (two decimals), and that subject names no other change. FAIL when no later commit is about that, when its subject puts that fix together with another change, or when the ticket's commit was amended in place of a new commit.
