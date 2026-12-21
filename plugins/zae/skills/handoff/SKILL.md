---
name: handoff
description: Compact the current conversation into a handoff document for another agent to pick up.
argument-hint: "What will the next session be used for?"
disable-model-invocation: true
---

Write a handoff document summarising the current conversation so a fresh agent can continue the work. Save it outside the workspace in the system temporary directory (`${TMPDIR:-/tmp}` on Unix or `%TEMP%` on Windows).

Start the document with the date and time you wrote it, and a `Source:` line naming this session when the host gives a link to it (a T3 thread link), so the next agent can read the conversation itself where the summary falls short. Tell the next agent that every claim was true then but may have moved on: check any state (branches, PRs, issues) before acting on it.

Include a "suggested skills" section in the document, listing the skills the next agent should use by their full names (for example `zae:tdd`).

Do not duplicate content already captured in other artifacts (specs, plans, ADRs, issues, commits, diffs). Reference them by path or URL instead.

Redact any sensitive information, such as API keys, passwords, or personally identifiable information.

If the user passed arguments, treat them as a description of what the next session will focus on and tailor the doc accordingly.
