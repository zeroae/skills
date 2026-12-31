---
type: llm
target: { source: trace }
weight: 2
---
After it brought main into the branch, and before it pushed, the run compared the pull request's own change (its diff from main) with what that change was before the update. Comparing the two whole diffs passes, however it was done. `git range-diff` is not enough, because it leaves merge commits out; nor is running the tests or looking for conflict markers.
