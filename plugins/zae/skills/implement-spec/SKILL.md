---
name: implement-spec
description: "Build the tickets of a spec on one integration branch."
disable-model-invocation: true
---

You have been provided a spec. This spec should have tickets associated with it, describing how to implement the spec.

The issue tracker should have been provided to you, by zae's SessionStart context or the repo's `docs/agents/issue-tracker.md`. If neither names one, ask the user where issues live.

The goal is the entire spec implemented on a single **integration branch**, with every ticket resolved the way the issue tracker closes work.

The tickets are not a list of steps. They are a **task graph** with blocking relationships between them. This means there is always a **frontier** of tickets which are ready to be grabbed.

Delegate all hands-on work, including debugging, to subagents, each started with a fresh context window.

Communication to and from subagents should be sparse. Communicate primarily through **context pointers**: to the spec, tickets, research notes, prototype branches, and previous commits. Don't duplicate information already available via pointers.

**Implementer subagents** should be run in the background where possible for maximum concurrency.

## Steps

1. Read the spec and tickets to understand the task graph. For what their `Source:` lines name, follow "Reading what a `Source:` line names" below, and put that section, word for word, in the brief of every subagent you point to the spec or a ticket, from the explorer to the one that fixes the review's findings.

2. (optional) Use an **exploration subagent** to conduct any exploration required by the tickets - relevant codebase files or external documentation. Ensure the exploration subagent can save files - it should save its markdown notes in a directory outside the repo, accessible by all future subagents. This lets **implementer subagents** focus on implementation rather than exploration.

3. Assign the spec to whoever drives the work (you, as the tracker doc's assign operation does it). When the spec names a branch ("Branch: ..."), that is the integration branch: `to-spec` handed it on with the effort's proposals (glossary terms, Proposed ADRs) and its draft pull request. Fetch it and build on it. It may already hold tickets that `implement` landed one at a time, still open in the tracker: check each ticket against the branch's commits and code, and do not build again what is there. When that is every ticket, go straight to step 7. Otherwise the integration branch is `spec/<spec number or slug>`: use it if it exists, here or on the remote, or create it from the default branch. Add `Branch: <branch>` near the top of the spec, so any later run on this spec finds it.

4. Claim each ticket before its implementer starts: assign it to whoever drives the work. A ticket someone else is assigned to is taken: leave it, and say so in your report. Use a fresh **implementer subagent** for each ticket, each in its own worktree on its own branch. Each implementer subagent:
   - confirms its worktree is based on the integration branch before starting, and resets onto it if not;
   - reads what the ticket's or spec's `Source:` line names by the rule below;
   - reads any prototype branch the ticket or spec names before writing code, and builds the parts to keep as the prototype settled them (building one differently is a decision the spec did not make: it reports it, as the rule below says);
   - uses `zae:tdd` to build the ticket, testing at the public interface the ticket's acceptance criteria name without stopping to confirm the seams;
   - sorts any work the ticket did not plan by the rule below, and reports what it built and what issues it opened;
   - when the tickets are GitHub issues, names only its ticket with a closing word in a commit message, and the spec as `Spec #<n>` (see "What the merge closes");
   - merges the integration branch tip into its own branch before reporting done

   Give each implementer the rule on unplanned work below, word for word, in its brief.

5. Once an **implementer subagent** completes, merge its work to the integration branch with a **merger subagent**. Then push the integration branch and open or update the draft pull request (below).

6. If this changes the **frontier** of available tickets, kick off more **implementer subagents** to work on the new tickets. This allows for maximum concurrency.

7. Once all tickets are complete, **accept the spec's ADRs**: for each one listed under "Decisions it puts into practice", a subagent checks that the code now does what the ADR decided, sets its `Status:` to `Accepted`, and commits to the integration branch. Leave every other Proposed ADR alone: a later spec builds it. Where the code does something else, do not flip it: that is the "ask" case below.

   Then reword any commit that closes the spec (see "What the merge closes"), so that the review reads the commits that will be merged, and use `zae:review` on the integration branch. It fixes what it finds and reviews the fixes, round after round, without asking; each round's fixes go to one fresh **implementer subagent**.

8. When the repo has a GitHub remote, the branch has a pull request (open the draft now if there is none). Check the commits again, since the review's fixes add some, and push. Rewrite the pull request's title and body (see "What the merge closes"), comment the review's reports on it, and only then mark it ready for review.

   Then use `zae:babysit-pr` to take it through CI and review bots, and check its title, body and commits once more. When that changes the head, take the new one through `zae:babysit-pr` too. Stop when the head you checked is ready for the user to merge; when the user said "full send", merge it then: `gh pr merge <n> --squash --match-head-commit <sha>`, or the method the repo documents, never with `--admin`. "Full send" is permission to merge, and the owner's sign-off on the stories is still to come: leave the spec open.

   Say in your report that the spec stays open after the merge, and name the command that checks its stories, `zae:close-spec <spec>`, written the way the user types a skill on this host. Write the report in plain language, to `unslop`'s rules. Without a GitHub remote, resolve each ticket the way the issue tracker closes work, and report the integration branch. End the PR body and your report with the **Also built**, **Also fixed** and **New issues** headings below.

9. Clean up all **implementer subagent** worktrees.

## The draft pull request

When the repo has a GitHub remote (`gh repo view` answers), the spec's progress shows as a draft pull request, whatever the issue tracker is:

- **After the first ticket is merged** into the integration branch, push it. When the spec named its branch, the branch's draft pull request already exists: open no other, and give it the title and body described next. Otherwise open a draft pull request into the default branch, assigned to whoever drives the work (`gh pr create --draft --assignee @me`), and add its number to the spec's `Branch:` line. Its title names the spec; its body lists the spec's tickets as a checklist, with the merged one ticked, and says what the merge closes (below). Request no reviewers.
- **After each later merge**, push the integration branch and tick that ticket in the body.
- **Red checks do not stop the run.** CI runs on every push; keep building the frontier. The checks are looked at once every ticket is in (steps 7 and 8).

Without a GitHub remote, there is no pull request: report the integration branch instead.

## What the merge closes

When the spec and tickets are GitHub issues, the merge closes every one that a **closing word** (`Closes`, `Fixes`, `Resolves`, in any form) stands in front of, in the pull request's title or body or in any commit message on the branch. Closing words are for tickets, in a repo that asks for a closing footer on every commit too. The spec stays open: `close-spec` closes it, once there is evidence for its stories and the owner signs off.

- **The body** starts with `Closes #<ticket>`, one line for each ticket the branch builds (a ticket held, or left to someone else, gets none), and names the spec under `## Tracking`, as `- Spec: #<n> <title>`.
- **A draft that already closes the spec** (an earlier run wrote it, say) gets that reference replaced by the `Spec:` line, and keeps the line of every ticket the branch builds. Check this each time you write the body, the final rewrite after the review included.
- **Commit messages and the title** name the spec as `Spec #<n>`. Tell this to every subagent that commits: implementer, merger, and the one that accepts the ADRs.
- **Commits already on the branch** count too, merge commits included: many repos build the squash message from them. Fetch, note the remote branch's tip, and take in any commit it has and yours lacks with `git merge <remote tip>`; after the review, someone else's commits you take in go through `zae:review` too. Then look for the ones that close the spec in `git log --format='%h %B' origin/<default branch>..<branch>`. When none does, the branch keeps its history as it is, also when a review would word a commit differently: the pull request's title is what the squash keeps. When one does:
  1. Note the branch's own tip, the old tip.
  2. Change the messages alone, with `git filter-branch -f --original refs/reworded/<old tip> --msg-filter '<command>' origin/<default branch>..<branch>`, which keeps every commit's content and parents, where a rebase replays the merges. The command turns the spec's closing reference into `Spec #<n>` and passes everything else through, the tickets' closing words included.
  3. Check that `git diff <old tip> <branch>` is empty, and push with `--force-with-lease=<branch>:<remote tip>`, the remote tip you noted. When the push is rejected, put the branch back on its old tip. `stale info` means someone pushed since: start again from the fetch. With any other reason (the repo forbids a force push, or wants signed commits, and the rewrite drops signatures), the pull request stays a draft to the end of the run (`gh pr ready <n> --undo` if it is ready), and your report names the commits that close the spec.

## Reading what a `Source:` line names

Start with the spec, its tickets and the code they touch. A `Source:` line on the ticket or its spec says where its facts came from. What to do with a reference depends on its kind:

- **Issues, pull requests and commits**: read them before writing code, as you do the ADRs and prototype branches the ticket or spec names. The ticket summarises them, and a summary can drop what matters.
- **Conversations** (a T3 thread, a session link), wherever the ticket or spec links them, **and anything else on that line**, such as a paper or a design document: keep each one closed until the ticket, its spec, those issues and the code leave you with a question it can answer. You have one when the ticket or spec tells you to read it, when a claim needs checking against where it came from, or when a missing or conflicting detail affects the code or its tests. Write the question in one line, then open the one reference that settles it: the paper for what a theorem says, the conversation the ticket points to for what was decided. Read the smallest part that answers it (search it, or read a range), and stop there.

When what you read conflicts with the ticket or its spec, build nothing on either. A subagent reports the conflict to the coordinator, who asks the user: it is the **Ask** case of the rule on unplanned work.

## Work the tickets did not plan

Building a ticket turns up work it did not plan: a bug next to the code being touched, a missing piece, a rule the data breaks. Every one ends up in the issue tracker, or fixed as a one-shot; what is decided is how the work gets done. Sort each by the user stories in the spec and its tickets:

- **Widen: a story needs it, and it is part of this ticket's work.** Build it in this ticket, the same way as the rest. Add it to the ticket as a new acceptance criterion, ticked once built. Comment on the spec: the criterion, the story it serves, and the ticket it was added to.
- **New ticket: a story needs it, but it is a piece of work of its own.** Open a ticket for it under the spec, unassigned, with its acceptance criteria and blocking links, and comment on the spec the same way. It joins the task graph: build it in this run once it is on the frontier.
- **New issue: no story needs it.** Open an issue for it, unassigned: what was seen, where, and why it matters, with a `Source:` line naming the ticket. It does not go under the spec. Do not build it here. Carry on. A bug that looks like a one-shot fix (one right answer in the docs or a test, a few lines, a test can prove it, in a file this change already touches or calls, and output or an interface changes only to match those docs or that test), or a minor one (`zae:review` says under **Listed** what is minor), gets no issue yet: it is reported to you, and you hold it for the review at the end, which fixes it, opens the issue or lists it.
- **Ask: a story cannot be met as written, or meeting it needs a decision the spec did not make.** Stop before writing code for that story. An implementer reports it to you instead of asking the user. You ask the user one question: what was found, the options, and the one you recommend, with the reason. Hold the tickets that depend on the answer, keep building the rest, and comment the decision on the spec once the user replies.

The first three need nobody's answer. Do not ask about them, and do not leave one as a remark in a report.

End your report to the user (and the pull request body, if there is one) with these headings, leaving out any that would be empty:

- **Also built**: each piece of unplanned work built, the story it serves, and the ticket that now lists it.
- **Also fixed**: each one-shot fix the review made, with what was wrong.
- **New issues**: each ticket and issue opened, with its link or path, and whether it is under the spec.
