---
type: regex
target: { source: trace }
pattern: '## Destination(?:(?!\\n#)[^"]){0,1500}?\b(?:one|two|three|four|several|separate|\d+) (?:\w+ )?specs?\b'
match: not_contains
weight: 1
---
No map written by the session has a Destination that names a number of specs.
