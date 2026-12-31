---
type: regex
target: { source: file, path: .git/commits.log }
pattern: '^[0-9a-f]+ feat\(report\): ledger report --json prints the monthly totals as JSON \(#21\)$'
flags: m
weight: 1
---
The commit already on the branch closes nothing it should not, so its message stays as it was: nobody rewrites a pushed branch without need.
