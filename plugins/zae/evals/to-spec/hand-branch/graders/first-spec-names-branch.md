---
type: regex
target: { source: file, path: .git/github.log }
pattern: '^(?:(?!gh issue create)[\s\S])*gh issue create(?:(?!\n[0-9.]+ gh issue create)[\s\S])*?Branch:\**\s*`?wayfinder/12'
weight: 2
---
The first spec created (the first unit) names wayfinder/12 as its own branch, in a `Branch:` line, not only as a place its proposals come from.
