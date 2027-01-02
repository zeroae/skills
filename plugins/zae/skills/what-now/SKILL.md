---
name: what-now
description: "Map of zae's skills, from idea to a closed spec: which one to call next. Use when unsure which skill fits, or when the user asks what to do now or where to start."
---

# What now

A map for orientation. Find the situation below, name the skill, and say how it starts. Before you say what a skill does, or that a step of it can be skipped, read its `SKILL.md`: the lines here are summaries.

A skill is named `zae:<name>` (or `<name>` in Antigravity). **(u)** marks a skill only the user can start. Tell the user how to start it on the current host and include the argument. For ticket 13, show `$zae:implement 13` in Codex, `/zae:implement 13` in Claude Code, or `/implement 13` in Antigravity.

Work lives in the issue tracker: an **effort** is a milestone, a **spec** is an issue in it, and a spec's **tickets** are its sub-issues, with blocking links between them. The SessionStart context names the files that describe the tracker and the conventions.

**Done when:** you have named the next skill and how it starts. Do not start the work it would do.

## Where are you?

| You have | Start with |
|---|---|
| A big, foggy effort, more than one session can hold | `zae:wayfinder` (u) |
| An idea you can sharpen in one session | `zae:grill-with-docs` (u) |
| A question only running code answers | `zae:prototype` |
| A question only reading answers | `zae:research` |
| A settled conversation, or a finished map, that should become buildable | `zae:to-spec` (u), then `zae:to-tickets` (u) |
| A ticket with no open blocker | `zae:implement` (u) |
| A spec whose tickets should all be built in one run | `zae:implement-spec` (u) |
| A branch to review | `zae:review` |
| Review findings to answer | `zae:receiving-code-review` |
| A pull request to write up, or to watch through CI | `zae:pr`, `zae:babysit-pr` |
| A finished build worth learning from, above all one that went badly | `zae:retro` (u), in that same session |
| A spec whose tickets are all merged | `zae:close-spec` (u) |
| Issues someone else opened | `zae:triage` (u) |
| Something broken that resists a first look | `zae:diagnosing-bugs` |

## The main flow: idea to a closed spec

1. **Sharpen.** `zae:grill-with-docs` (u) interviews the user about the idea and records what it settles in the glossary and ADRs. An effort too big for one session goes to `zae:wayfinder` (u) instead: a map of decision tickets in the effort's milestone, resolved one at a time, which hands off to `zae:to-spec` once the way is clear and never straight to a build.
2. **Answer what talk cannot.** A question that needs running code goes to `zae:prototype`, on a `prototype/` branch of its own; one that needs reading goes to `zae:research`, which leaves a cited note. `zae:handoff` (u) carries the thread to another session and back.
3. **Plan.** `zae:to-spec` (u) turns the conversation or the finished map into specs, one per unit that can merge on its own, in the effort's milestone. `zae:to-tickets` (u) splits a spec into tickets with blocking links.
4. **Build.** `zae:implement` (u) takes one ticket to a reviewed change: `zae:tdd` to build, `zae:review` to review, each finding through `zae:receiving-code-review`. `zae:implement-spec` (u) takes all of a spec's tickets to one pull request.
5. **Ship.** On GitHub, `zae:implement` and `zae:implement-spec` end at a pull request that is ready to merge; add "full send" when starting either one and it is merged too. `zae:pr` writes the pull request's title and body. `zae:babysit-pr` watches it through CI and review bots, and `zae:leaving-pr-comments` formats any comment posted on it.
6. **Look back.** `zae:retro` (u), after a build, above all one that went badly: it looks back over the session and proposes changes to the agent's environment, not the code. A mechanical mistake becomes an automated check, a judgement call becomes a coding standard for `zae:review`, and a file that was hard to find gets a navigation pointer. Run it in the session it looks back on, before `/clear`; after that, give it that session's log.
7. **Close.** `zae:close-spec` (u), once the spec's tickets are merged: evidence that each user story works in the real app, written on the spec, and the spec closed on the owner's sign-off. The milestone closes after its last spec.

`zae:tdd`, `zae:review` and `zae:pr` also stand alone: a behaviour built test-first with no ticket, a review of any branch, a pull request body.

## On-ramps

- **Issues piling up**: `zae:triage` (u) sorts what someone else opened through the `triage:` labels, and places each one under the spec whose story needs it, or under none.
- **Something broken**: `zae:diagnosing-bugs` builds a command that fails on this bug before it theorises, writes the cause on the issue, then fixes it the way `implement` builds a ticket, up to a ready pull request. Then `zae:retro` (u), in the same session, asks what would have prevented the bug.

## Codebase and words

- `zae:codebase-design`: the deep-module vocabulary (module, interface, depth, seam) to design a change with.
- `zae:domain-modeling`: the glossary and the ADRs: a fuzzy term, an overloaded word, a decision that is hard to reverse.

## Helpers

- `zae:grilling`: the interview under `zae:grill-with-docs`, `zae:triage` and `zae:wayfinder`, with no paper trail.
- `zae:council`: a review by three models of different providers, for a large or risky change.
- `zae:wait-what` (u): re-pitch a message that did not land, in plain words.
- `zae:wizard`: a script that walks a person through steps only they can take (credentials, a dashboard, a cutover).
- `zae:writing-for-agents`: writing skills and agent documents.
- `zae:unslop`: cut AI tells from any writing.
- `zae:what-now`: this map.

## Scripts

They are in the plugin's `scripts/` folder, two levels up from this file. Each needs no setup and is run from inside the repo.

- `../../scripts/frontier <map or spec> [--claim]`: the open tickets nobody holds and nothing blocks, and a claim on the first.
- `../../scripts/drift <map>`: how far a map has moved from where it was charted, in tickets and Destination changes.
- `../../scripts/labels [--apply]`: the labels the repo lacks.
- `../../scripts/changelog [<range>] [--tag <version>]`: release notes from git history.
