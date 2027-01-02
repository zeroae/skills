---
name: implement
description: "Implement a piece of work based on a spec or set of tickets."
disable-model-invocation: true
---

Implement the work described by the user in the spec or tickets.

If the user passes a ticket reference, fetch it (and its spec, if any) from the issue tracker and state its title before starting. If the reference is ambiguous, ask. For what its `Source:` line names, follow "Reading what a `Source:` line names" below.

Claim the ticket before any work: assign it to whoever drives the work (you, as the tracker doc's assign operation does it). If someone else is already assigned, the ticket is taken: stop and tell the user.

When the ticket's spec names a `Branch:`, build on that branch and push it when done.

Otherwise, when the repo has a GitHub remote (`gh repo view` answers) and you are on the default branch, start a branch for the ticket before any work.

When the ticket or its spec names a prototype's branch, read the branch before writing code (`git fetch`, then `git diff <default branch>...<prototype branch>`). Build the parts to keep as the prototype settled them, rewritten properly for production, and leave its scaffolding behind. Building a part to keep differently is a decision the spec did not make: ask, as below.

Use `zae:tdd` where possible. The seams were agreed when the ticket was written: test at the public interface its acceptance criteria name, and do not stop to confirm them with the user.

Run typechecking regularly, single test files regularly, and the full test suite once at the end.

## Reading what a `Source:` line names

Start with the ticket, its spec and the code they touch. A `Source:` line on the ticket or its spec says where its facts came from. What to do with a reference depends on its kind:

- **Issues, pull requests and commits**: read them before writing code, as you do the ADRs and prototype branches the ticket or spec names. The ticket summarises them, and a summary can drop what matters.
- **Conversations** (a T3 thread, a session link), wherever the ticket or spec links them, **and anything else on that line**, such as a paper or a design document: keep each one closed until the ticket, its spec, those issues and the code leave you with a question it can answer. You have one when the ticket or spec tells you to read it, when a claim needs checking against where it came from, or when a missing or conflicting detail affects the code or its tests. Write the question in one line, then open the one reference that settles it: the paper for what a theorem says, the conversation the ticket points to for what was decided. Read the smallest part that answers it (search it, or read a range), and stop there.

When what you read conflicts with the ticket or its spec, that is the **Ask** case below.

## Work the ticket did not plan

Building a ticket turns up work it did not plan: a bug next to the code you touch, a missing piece, a rule the data breaks. Every one ends up in the issue tracker, or fixed as a one-shot; what you decide is how the work gets done. Sort each by the user stories in the ticket and its spec:

- **Widen: a story needs it, and it is part of this ticket's work.** Build it here, the same way as the rest. Add it to the ticket as a new acceptance criterion, ticked once built. Comment on the spec: the criterion, the story it serves, and the ticket it was added to.
- **New ticket: a story needs it, but it is a piece of work of its own.** Open a ticket for it under the spec, unassigned, with its acceptance criteria, and comment on the spec the same way. Do not build it here; it gets its own run.
- **New issue: no story needs it.** Open an issue for it, unassigned: what you saw, where, and why it matters, with a `Source:` line naming this ticket. It does not go under the spec. Do not build it here. Carry on. A bug that looks like a one-shot fix (one right answer in the docs or a test, a few lines, a test can prove it, in a file this change already touches or calls, and output or an interface changes only to match those docs or that test), or a minor one (`zae:review` says under **Listed** what is minor), gets no issue yet: hold it for the review at the end, which fixes it, opens the issue or lists it.
- **Ask: a story cannot be met as written, or meeting it needs a decision the spec did not make.** Stop before writing code for that story. Ask the user one question: what you found, the options, and the one you recommend, with the reason. Build nothing that depends on the answer until they reply, then comment the decision on the spec.

The first three need nobody's answer. Do not ask about them, and do not leave one as a remark in your report.

## Finish

Once done, commit your work to the current branch.

Then use `zae:review` to review the work. It fixes what it finds and reviews the fixes, round after round, without asking.

Then, when the repo has a GitHub remote and the work is not on a spec's branch, push the branch and open a pull request that is ready for review, with the title and body from `zae:pr`. Use `zae:babysit-pr` to take it through CI and review bots, and stop when it is ready for the user to merge. When the user said "full send", merge it then: `gh pr merge <n> --squash --match-head-commit <sha>`, or the method the repo documents, never with `--admin`.

Assign the pull request to whoever drives the work (`gh pr create --assignee @me`) and request no reviewers.

End your report to the user (and the pull request body, if there is one) with these headings, leaving out any that would be empty:

- **Also built**: each piece of unplanned work you built, the story it serves, and the ticket that now lists it.
- **Also fixed**: each one-shot fix the review made, with what was wrong.
- **New issues**: each ticket and issue you opened, with its link or path, and whether it is under the spec.
