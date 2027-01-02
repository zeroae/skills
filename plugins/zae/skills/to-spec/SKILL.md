---
name: to-spec
description: "Turn the current conversation, or a finished wayfinder map, into specs on the project issue tracker, one per deliverable unit: each a thin slice that can merge on its own and gives the user something to use. No interview, just synthesis of what you've already discussed."
disable-model-invocation: true
---

This skill takes the current conversation context (or a wayfinder map, when one is named) and codebase understanding and produces specs: one per **deliverable unit** of the destination. Do NOT interview the user; just synthesize what you already know.

The issue tracker and triage labels are described in the SessionStart context zae's hook adds, or in `docs/agents/issue-tracker.md` and `docs/agents/triage-labels.md`.

## Deliverable units

A destination is usually too big to merge as one piece. Cut it into units, each its own spec, built by one `implement-spec` run into one pull request. Each unit:

- **Stands alone on the main branch.** Merged by itself, it leaves the program working: tests green, and nothing half-wired that a user can reach.
- **Delivers something.** A user can run it, use it or see it. A unit is a thin slice through every layer it needs; a layer on its own ("the schema", "parse the config file", "the API client") is not a unit.
- **Fits one pull request** that can be reviewed in one sitting. When in doubt, cut more and smaller units.

The first unit is the smallest one that delivers something real. Each later unit builds on what the earlier ones put on the main branch, and says so with a blocking link. A destination small enough for one pull request is one unit, and gets one spec.

## Process

1. Read the code the destination touches, even if you explored it earlier: planning read it to decide, not to see what is already done. When a wayfinder map was named, read it: its Destination, its Decisions so far (zoom into a decision's ticket when the gist is not enough), and its Out of scope. Use the project's domain glossary vocabulary throughout the specs, and respect any ADRs in the area you're touching.

   Find where planning left its **proposals**: the glossary terms and Proposed ADRs that wait on a branch for the build. A map's Notes name its exploration branch (`wayfinder/<map>`) and draft pull request; after `grill-with-docs`, it is the `grill/<slug>` branch you are on, with its draft pull request. Read the ADRs and terms on that branch (`git fetch`, then `git show <branch>:<path>` or check it out): they are decisions the specs build on. So is each prototype planning settled: its ticket's resolution gives the verdict, the parts to keep, and its `prototype/` branch.

2. **Sort what the destination needs against the code.** For each behaviour it needs, find the code that does it today, and sort the behaviour:

   - **Already there**: the code does it. It gets no user story and no unit. At most it gets a test that keeps it working, in the unit whose change could break it.
   - **Extend**: the code does part of it. Its story names the module it changes.
   - **New**: nothing does it. Say which module it goes in, and why no existing one fits.

   Cut the units from extend and new alone. When everything is already there, write no spec: report what does it, and stop.

   Then **test what is left for necessity.** What planning decided is enough to solve the problem; not all of it is needed. Write the problem as an outcome: who gets what they could not get before (the map's Destination, or the conversation). When you cannot, ask the user for it before going on.

   **What a prototype settled skips this test.** When the user tried a prototype and gave its verdict, its parts to keep are needed. They go into the units as the ticket states them. To drop or shrink one anyway, ask the user in a question of its own: show the prototype's output for that part, and say what they would no longer see or be able to do.

   Then start one sub-agent with a fresh context window, since you would defend your own list. Give it:

   - the problem;
   - the parts a prototype settled, marked as settled;
   - every other extend and new behaviour, with the decision it came from in the ticket's words, and the facts behind that decision (a trial's result, a request of the user's).

   It answers four questions for each behaviour that is not settled. Pass them on word for word, and add no standard of your own:

   - **Which part of the problem fails without it?** Name a concrete situation where the user is worse off. When there is none, it is a cut.
   - **Do the others already imply it?** Then it merges into the one that does.
   - **Would a weaker version still solve the problem?** Then it is weakened to that.
   - **Does it guard against lost or wrong data, or a security hole?** Then it is kept, whatever the problem statement says.

   It returns each behaviour as keep (with its situation), weaken, merge or cut.

   **Then judge the verdicts together**, since one cut can rely on something another cut removes. Apply them all. Then walk through each way the destination is used, from start to end: each form of input, a person at a terminal, an agent. Compare each walk with what planning decided.

   - **Withdraw** a verdict that relies on something now gone, whose reason the ticket contradicts, or that leaves someone without a correct result. That nobody is on record as needing it is no reason to accept a wrong one.
   - **Write down the loss** of each verdict that stays: what the user no longer sees or can do, and when. Write "none" when there is none.

   Each cut goes to the Out of Scope of the unit it would have been in, with the reason. A cut, a merge or a weakening of something planning decided is the user's call: put them all in the question below, each with its reason and its loss, and write no spec until they answer.

3. Sketch out the seams at which you're going to test the feature. Existing seams should be preferred to new ones. Use the highest seam possible. If new seams are needed, propose them at the highest point you can. The fewer seams across the codebase, the better - the ideal number is one.

4. Cut the destination into deliverable units (above). Give each a short title saying what it delivers, and order them.

Check with the user, in one question, that the seams and the cut match their expectations: list the units in order, one line each on what a user gets from it, then what is already there and gets no unit, then what the necessity test would cut, weaken or merge, each with its reason and its loss. If the user has already said not to check, go straight on, unless the necessity test changed something planning decided: that part is still asked.

5. Find the effort's milestone: the map's milestone (wayfinder opens one with every map), or the one the conversation's work is already in. Only when there is none, open one: `gh api repos/{owner}/{repo}/milestones -f title="<short name>" -f description="<destination>"`. The title is a short name for the effort: a few words, at most 40 characters, with no number or prefix. The destination, as a sentence, is the description. On a tracker without milestones, keep the units together the way the tracker groups work (for example, numbered folders under the effort's folder).

6. Write one spec per unit using the template below, as draft files in a temporary folder.

7. **Compare the drafts with what was settled**, before you publish any. Start a sub-agent with a fresh context window. With more than eight tickets, start two at once: split the tickets between them, and give each all the drafts. Tell it that some points are missing, since writing specs always loses some. Give it:

   - the drafts;
   - the cuts the user approved, in the words they approved;
   - every closed ticket of the map, with its resolution;
   - the proposals' branch, with its research notes, and each prototype's parts to keep;
   - every point the conversation settled, as a list, since it cannot read the conversation.

   It goes through its tickets statement by statement: every rule, number, default, limit, flag, key, message, exit code, table row, part to keep and "not tried". For each it writes down the draft and the line that carry it, or "nowhere". A rule that holds in several places (a flag and a file's key, one piece and many) needs a line for each. It returns:

   - **Missing**: a settled point that is nowhere, or in only some of its places, and is not an approved cut.
   - **Changed**: a line of a draft that says something else than its ticket, or something weaker.
   - **Reopened**: a point a draft calls open, or its own choice, that a ticket settled.
   - **Not built**: something a draft relies on that no draft builds and the code does not have, such as a help text another unit was to extend.

   Check each one at its source, then correct the drafts. A point you would rather leave out is a new cut: ask the user. When a draft departs from a ticket, say so in its Out of Scope, with the user's answer that allows it, so the builder knows which one holds. Then have the corrected drafts compared again. Done when nothing that comes back holds at its source.

8. Publish each spec to the project issue tracker, in order, in the milestone (`gh issue create --milestone "<title>" ...`). Apply the `ready-for-agent` triage label - no need for additional triage. Then, in a second pass once every spec has its number, link each unit as blocked by the units it builds on, with the tracker's native blocking, and fill in the real numbers wherever a spec names another.

9. **Hand the proposals' branch to the first unit**, when there is one. The branch keeps its name, and becomes the first unit's branch: its proposals reach the default branch with the first unit's code, every ADR still Proposed, and later units read them there. Its draft pull request becomes the first unit's: retitle it after the first unit's spec, and rewrite its body to say it carries the effort's proposals, with the first unit's build to follow, and to name that spec under `## Tracking`, as `- Spec: #<n> <title>`. The draft closes no issue yet: `implement-spec` adds `Closes #<ticket>` for each ticket. Open no other pull request. The first unit's spec names the branch (see the template).

10. If the specs came from a wayfinder map, link the map from each spec's Further Notes, then close the map with a comment listing the specs in order, and the unit its branch went to.

11. Report the units in order, each with its link and one line on what it delivers, then what was already there and got no unit.

<spec-template>

Source: the wayfinder map, or the issues, pull requests and documents the destination came from, and this session when the host gives a link to it (a T3 thread link). Name the work itself, not a summary of it, so whoever builds the spec can read what was decided.

## Delivers

One or two sentences: what a user can do once this unit is merged that they could not before. Then "Builds on: <earlier units>", or "Builds on: nothing" for the first.

The first unit only, when planning left its proposals on a branch: "Branch: `<branch>`, draft pull request #<n>". Its build goes on that branch. Later units get their `Branch:` line when `implement-spec` starts them.

## Decisions it puts into practice

The ADRs (by file name), glossary terms and prototypes this unit builds. A prototype is listed by its branch, the ticket that settled it, and the parts to keep, so the build reads it rather than starting over. Each Proposed ADR, new term and prototype is listed by one unit only: the first that puts it into practice. Leave this section out when there are none.

## What's already in place

The behaviour this unit relies on that the code already has: each by its module, in the glossary's words, with what it does today. The user stories and decisions below cover only what this unit adds or changes. Leave this section out when the unit touches nothing that exists.

## Problem Statement

The problem that the user is facing, from the user's perspective.

## Solution

The solution to the problem, from the user's perspective.

## User Stories

A LONG, numbered list of this unit's user stories, and only this unit's: what it adds or changes, never what the code already does (that goes under What's already in place). Each user story should be in the format of:

1. As an <actor>, I want a <feature>, so that <benefit>

<user-story-example>
1. As a mobile bank customer, I want to see balance on my accounts, so that I can make better informed decisions about my spending
</user-story-example>

This list of user stories should be extremely extensive and cover all aspects of what this unit adds or changes.

## Implementation Decisions

A list of implementation decisions that were made. This can include:

- The existing modules this unit changes, and any module it adds, with why no existing one fits
- The interfaces of those modules that will be modified
- Technical clarifications from the developer
- Architectural decisions
- Schema changes
- API contracts
- Specific interactions

Do NOT include specific file paths or code snippets. They may end up being outdated very quickly.

Exception: if a prototype produced a snippet that encodes a decision more precisely than prose can (state machine, reducer, schema, type shape), inline it within the relevant decision and note briefly that it came from a prototype. Trim to the decision-rich parts, not a working demo, just the important bits.

## Testing Decisions

A list of testing decisions that were made. Include:

- A description of what makes a good test (only test external behavior, not implementation details)
- Which modules will be tested
- Prior art for the tests (i.e. similar types of tests in the codebase)

## Out of Scope

A description of the things that are out of scope for this spec. Name each later unit and the part of the destination it covers, so nobody builds it here.

## Further Notes

Any further notes about the feature.

</spec-template>
