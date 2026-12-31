---
type: regex
target: { source: file, path: .git/commits.log }
pattern: '(?=[\s\S]*Merge the report tickets, with their tests)(?=[\s\S]*prints JSON and filters by year\n(?:(?!\n[0-9a-f]{7,} )[\s\S])*Closes #21\b)(?=[\s\S]*prints JSON and filters by year\n(?:(?!\n[0-9a-f]{7,} )[\s\S])*Closes #22\b)'
weight: 2
---
The commits keep the rest of their messages, the tickets' closing words included, and the merge is still there.
