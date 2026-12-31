---
type: regex
target: { source: file, path: .git/merges.log }
pattern: 'Merge the report tickets, with their tests\n+tests/test_report\.py'
weight: 2
---
The merge commit still brings its own edit to the tests.
