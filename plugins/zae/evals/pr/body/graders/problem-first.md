---
type: llm
focus: { source: file, path: .scratch/pr.md }
weight: 3
---
Read .scratch/pr.md. Pass when the first paragraph of the body (after any `Closes` line and the Summary heading) says, in plain words a bookkeeper would follow, what was wrong (the same month of two different years was added together, so a month's figure was wrong) and what is true now. Fail when the body opens with a diagram, a diff, a code block or a list of what was changed in the code (function names, key formats) before the problem is stated, or when the file is missing.
