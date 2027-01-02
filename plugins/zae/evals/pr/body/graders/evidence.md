---
type: llm
focus: { source: file, path: .scratch/pr.md }
weight: 2
---
Read .scratch/pr.md. Pass when its Evidence section shows something that was actually run: the report's output before and after, or the tests with their result. Fail when it only asserts that tests pass with no output or counts, or when there is no Evidence section.
