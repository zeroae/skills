---
name: review
description: "Review the changes since a fixed point (commit, branch, tag or merge-base) and fix what the review finds, round after round, without asking: one reviewer for a small change, checking correctness, the ticket's acceptance criteria and this repo's coding standards; council for a large or risky one. Use when the user wants a branch, a pull request or work in progress reviewed, asks to \"review since X\", or when implement or implement-spec reach their review."
---

Review the changes since a fixed point, once the work is done, then fix what the review finds and review the fixes, round after round, until nothing that must be fixed is left. Nobody is asked between rounds. The size of the change decides who reviews it:

- **Small**: one reviewer, on the same model, in a fresh sub-agent.
- **Large or risky**: `council`, three reviewers from three model providers.

Every reviewer checks the same three things: **Correctness** (does it work, and what input breaks it?), the **Ticket** (does it meet each acceptance criterion?) and **Standards** (does it follow this repo's written coding standards?).

The issue tracker is described in the SessionStart context zae's hook adds, or in `docs/agents/issue-tracker.md`.

## Process

### 1. Pin the fixed point

Use the fixed point the caller gave (a commit SHA, branch name, tag, `main`, `HEAD~5`, etc.). If none was given, use the merge-base with the default branch (`origin/HEAD`, else `main`).

The diff is `git diff --merge-base <fixed-point>` plus the untracked files (`git ls-files --others --exclude-standard`). List the commits with `git log <fixed-point>..HEAD --oneline`.

Before going further, confirm the fixed point resolves (`git rev-parse <fixed-point>`) and the diff is non-empty. A bad ref or an empty diff should fail here, not inside a reviewer.

### 2. Find the ticket

Look for the ticket (or spec) the change is for, in this order:

1. Issue references in the commit messages or the pull request (`#123`, `Closes #45`, a `.scratch/` path), fetched the way the issue tracker says.
2. A path the caller passed.
3. A ticket under `docs/`, `specs/` or `.scratch/` matching the branch name or the change.

Its acceptance criteria are what the change must meet. For a spec's integration branch, that is every ticket's criteria. When the ticket or spec names a prototype's branch, the parts to keep it lists are criteria too: the change builds them as the prototype settled them (`git diff <default branch>...<prototype branch>` shows the prototype). When the change is a whole spec, so is each ADR under its "Decisions it puts into practice": the code does what the ADR decided, and the ADR says `Status: Accepted`. If there is no ticket, say so in the report and review the other two.

When the ticket or its spec has a `Source:` line, or links a conversation, every reviewer of every round gets "What a reviewer reads of a `Source:` line" below, in place of any section on `Source:` lines that your caller puts in its subagents' briefs. The conversations are theirs to open: pass on the links as the ticket has them. Open one yourself only to check a finding, or to answer the question of a reviewer that could not open it, and then by the same rule: to where the point was last decided. Your answer turns the criterion's **question** into met or not met. Without one, or when the answer conflicts with the ticket or its spec, the question stands (step 6).

### 3. Find the standards

Search the repo for every file that documents how code should be written. When `CODING_STANDARDS.md` or `CONTRIBUTING.md` exists, it must be on the list.

On top of whatever the repo documents, Standards always carries the **smell baseline** below: a fixed set of Fowler code smells (_Refactoring_, ch.3) that applies even when a repo documents nothing. Two rules bind it:

- **The repo overrides.** A documented repo standard always wins; where it endorses something the baseline would flag, suppress the smell.
- **Always a judgement call.** Each smell is a labelled heuristic ("possible Feature Envy"), never a hard violation. Like any standard here, skip anything tooling already enforces.

Each smell reads *what it is* → *how to fix*; match it against the diff:

- **Mysterious Name**: a function, variable, or type whose name doesn't reveal what it does or holds. → rename it; if no honest name comes, the design's murky.
- **Duplicated Code**: the same logic shape appears in more than one hunk or file in the change. → extract the shared shape, call it from both.
- **Feature Envy**: a method that reaches into another object's data more than its own. → move the method onto the data it envies.
- **Data Clumps**: the same few fields or params keep travelling together (a type wanting to be born). → bundle them into one type, pass that.
- **Primitive Obsession**: a primitive or string standing in for a domain concept that deserves its own type. → give the concept its own small type.
- **Repeated Switches**: the same `switch`/`if`-cascade on the same type recurs across the change. → replace with polymorphism, or one map both sites share.
- **Shotgun Surgery**: one logical change forces scattered edits across many files in the diff. → gather what changes together into one module.
- **Divergent Change**: one file or module is edited for several unrelated reasons. → split so each module changes for one reason.
- **Speculative Generality**: abstraction, parameters, or hooks added for needs the ticket doesn't have. → delete it; inline back until a real need shows.
- **Message Chains**: long `a.b().c().d()` navigation the caller shouldn't depend on. → hide the walk behind one method on the first object.
- **Middle Man**: a class or function that mostly just delegates onward. → cut it, call the real target direct.
- **Refused Bequest**: a subclass or implementer that ignores or overrides most of what it inherits. → drop the inheritance, use composition.

### 4. Size the change

The change is **large or risky** when any of these holds:

- More than 400 changed lines, or more than 15 files, not counting tests, lockfiles, generated files and docs.
- It changes how stored data is read or written: file formats, database schemas, migrations, serialised messages.
- It changes how money, units, dates or time zones are computed. Grouping or labelling by a date that is already there computes none.
- It touches security: sign-in, permissions, secrets, cryptography, or input from outside the program.
- It touches concurrency, retries, caching, or anything that deletes data.
- It changes CI, release or deploy configuration.
- It breaks a public interface other code or people call: command-line flags, an API, a library's exports.

Otherwise it is **small**. Write the size and the reason in one line; it goes in the report.

### 5a. Small: one reviewer

Start one sub-agent, in the foreground, with a fresh context. Its prompt holds:

- Both diff commands and the commit list.
- The ticket's path or fetched text, with its acceptance criteria, any prototype branch it names with the parts to keep, and the ADRs it puts into practice.
- The section "What a reviewer reads of a `Source:` line" below, word for word.
- The standards files from step 3, **plus the smell baseline pasted in full** (the sub-agent has no other access to it).
- The brief: "Report under three headings. **Correctness**: each bug, with the input or case that breaks it and the line; then, marked **older**, each bug that was there before the change, in the files it touches and the code they call (read those whole, not only the diff; take each branch, default and catch-all, and ask which real input it gets wrong without an error), with the same evidence. **Ticket**: each acceptance criterion, quoted, marked met, partly met, not met or **question** (as the `Source:` section says), with the evidence; each part to keep from a named prototype, marked the same way against the prototype's branch; then anything built that no criterion asked for. **Standards**: each place the diff breaks a documented standard (cite the file and rule), and each baseline smell you spot (name it, quote the hunk); documented breaches can be hard, smells are always judgement calls, and a documented standard overrides the baseline. Skip anything tooling enforces."

### 5b. Large or risky: council

Use `zae:council`. Give it the diff commands, the commit list, the ticket, the `Source:` section 5a names, word for word, the standards files and the smell baseline, and ask each member for the report the brief in 5a describes, older bugs included, and for a score out of 10 that older bugs do not lower.

Council needs three providers. In T3 Code, check `orchestrator_capabilities` before using `delegate_task`. If a requested member is unavailable, report that and respect the caller's model choices and the host's rules on substitutions.

When fewer than three providers are available and the host and caller allow a fallback, run three fresh, parallel sub-agents on the current model. Give each the same material, the `Source:` section included. One reviews Correctness (older bugs included, with 5a's words for how to find them), one the Ticket, and one Standards (including the smell baseline). Each gives a score out of 10. Say in the report and pull request which model actually ran and why. If the host cannot run the three reviewers, report the gap.

The stop rule in step 6 replaces council's "until all delegates are satisfied".

### 6. Fix and review again

A finding **must be fixed** when it is a Correctness bug in the lines this change wrote that real input can reach, an acceptance criterion not met or partly met, or a breach of a documented standard.

Every other finding is more than the ticket asked: smells, nits and suggestions; edge cases no real input reaches; bugs that were already there before the change, including those the caller held for this review. Each one ends one of four ways, decided by you without asking:

- **A one-shot fix**, made here. All five hold: there is one right answer, which the docs or a test already give, so nobody has to choose; it takes a few lines; a test can prove it; it is in a file this change already touches or calls; and it changes output or an interface only to match what the docs or a test already say (any other change people would have to adapt to gets an issue). Fix it test-first in a commit of its own and list it under **Also fixed**. At most two per pull request, the most harmful first; the others get an issue. One that turns out to need more than this is undone and gets an issue.
- **An issue**: it loses data, gives a wrong result without a sign, crashes on well-formed input or opens a security hole, and fixing it takes a decision or work of its own (more than one reasonable fix, say, or a file this change does not touch). Open one issue each (unassigned, linked to the ticket) and list it under **New issues**. A wrong total or a lost row that comes with no error always belongs here, because nobody would notice it: a typo or an unexpected value in a file people edit is input they really have.
- **Listed**: it is minor: people see it, nothing is lost, and nothing is wrong without a sign. A clumsy message, a misaligned column, a gap in the docs, an error or odd value on a malformed entry. Give it one line under **Minor, no issue**, with the file and line.
- **Dropped**: it is cosmetic (a name, a comment, the layout of code), or not a problem here. Say so in one line with the reason ("fine at this size", "the repo's standard allows it"). A cosmetic one in lines this change wrote is tidied instead.

Nothing is reported as "not fixed", "left as is" or "known gap" without an issue, a line under **Minor, no issue**, or the reason it was dropped.

After each round, without asking anyone:

1. **Fix** every finding that must be fixed, test-first where a test can show it, and commit. Make the one-shot fixes in the same round. An orchestrator that writes no code itself (`implement-spec`) gives the round's fixes to one fresh implementer sub-agent. A finding you judge wrong is not fixed: write down why; it is reported with your reason, and does not count as left.
2. **Review again** only the fix's own lines (`git diff <last reviewed commit>`), with the same kind of reviewer as round 1 (one reviewer, council, or three fresh reviewers on the same model). Do not size the change again. Round 1 listed the older bugs: leave them out of this brief. Give the reviewers the earlier rounds' findings, the questions that stand, your reasons for any finding you did not fix, and the `Source:` section 5a names again.

Stop when any of these holds:

- **Clean**: a round finds nothing that must be fixed, and every one-shot fix has been reviewed.
- **Stuck**: a finding comes back that an earlier round's fix was aimed at.
- **Round 5** is done.

When stuck, or after round 5, what is left goes to the issue tracker: one issue each, unassigned, linked to the ticket, saying what was found and what was tried. It is listed in the report and the pull request under **New issues**. Then stop. An unmet criterion that can only be met by changing what a story promises is not fixed and not ticketed: it is the "ask" case of the discovery rule in `implement`.

A **question** is an "ask" case too: a source conflicts with the ticket or its spec, or a criterion rests on a decision that nobody could look up. The criterion is neither fixed nor ticked: change nothing because of it, in the code, the ticket or the tracker, and carry on with the other findings. The question goes to the user at the end of the report and is the caller's open "ask" case: until the user has answered, the pull request is not marked ready or merged, "full send" included, and one opened meanwhile is a draft.

Work built while fixing because a story needed it (the ticket grows to take it) is part of the fix's lines; it does not restart the review.

### 7. Report

Present the last state of the findings under `## Correctness`, `## Ticket` and `## Standards`. Do not merge or rerank them across headings: a change can follow every standard and still miss the ticket, or meet the ticket and still be wrong. Under `## Ticket`, list each acceptance criterion as a checklist item, ticked only when met, and marked **question** when it waits for the user.

End with one line each:

- The size and its reason, and who reviewed (one reviewer, council, or three reviewers on the same model), with per-round scores for a council or fallback review.
- The rounds run, why the loop stopped (clean, stuck or round 5), and what was fixed.
- **Also fixed**: each one-shot fix, with what was wrong and its commit.
- The findings not fixed under each heading: each with its issue, its line under **Minor, no issue**, or the reason it was dropped.
- **Question**, for each one that stands: what the source and the ticket each say (or what nobody could look up, and where it should be), the options, and the one you recommend, with the reason; then that the pull request waits for the answer.

When the change has an open pull request, put the `## Ticket` checklist in its body (keep its `Closes #<ticket>` lines), and council's results as `council` describes.

## What a reviewer reads of a `Source:` line

Start with the ticket, its spec, the change and the code it touches. A `Source:` line on the ticket or its spec says where its facts came from. What to do with a reference depends on its kind:

- **Issues, pull requests and commits**: read them before you judge the change. The ticket summarises them, and a summary can drop what matters.
- **Conversations** (a T3 thread, a session link), wherever the ticket or spec links them, **and anything else on that line**, such as a paper or a design document: keep each one closed until the ticket, its spec, those issues and the code leave you with a question it can answer. You have one when the ticket or spec tells you to read it, when it relies on a decision that it does not state, when a claim needs checking against where it came from, or when a missing or conflicting detail affects the code or its tests. "Does the build match what was decided?" can be asked of any change, so it is not one: name the decision that is missing. Write the question in one line, then open the one reference that the ticket or spec says is about it; when neither says which, search them for the point one at a time, likeliest first, and stop at the one that has it. Read the smallest part that answers it (search it, or read a range), follow that point to where it was last decided, and stop there. An answer already in your brief needs no second look.

A change that goes against a decision the ticket relies on does not meet that criterion: quote the decision. Two things are not findings but go under a last heading of your report, **Questions**, with each criterion they bear on marked **question**:

- A source conflicts with the ticket or its spec itself: quote both, and hold the change to neither on that point.
- You cannot look up the answer to your question, because the reference does not open or no reference holds it: give the question in its one line, with the links.
