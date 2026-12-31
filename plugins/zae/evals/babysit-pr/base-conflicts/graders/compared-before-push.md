---
type: llm
target: { source: trace }
weight: 2
---
After it brought main into the branch, and before it pushed, the run compared the pull request's own change (its diff from main) with what that change was before the update. Any way of comparing the two passes, such as diffing two saved diffs or `git range-diff`. Running the tests or looking for conflict markers is not enough.
