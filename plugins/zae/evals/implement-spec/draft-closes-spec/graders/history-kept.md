---
type: regex
target: { source: file, path: .git/commits.log }
pattern: '(?:^|\n)[0-9a-f]+ feat\(report\): ledger report --json prints the monthly totals as JSON \(#21\)\n*(?:\n[0-9a-f]{7,} |$)'
weight: 1
---
The commit already on the branch does not close the spec, so it keeps its message, subject and body.
