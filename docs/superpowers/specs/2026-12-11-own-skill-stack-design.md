# A skill stack of our own

Date: 2026-12-11, revised 2026-12-12. Status: approved 2026-12-12.

## Why

In this document, **the owner** is the person the stack works for: the one who owns the repo, the map and the decisions.

The owner plans and builds apps with foresight's skills, which are forks of Matt Pocock's. They work inside the FINsight repo, but four things go wrong elsewhere:

1. **Reviews misfire.** Three reviewers run on every change. On a small change that is too much. On a change whose ticket widens, each widening restarts the reviews, and the owner is asked to look 4 or 5 times.
2. **Discoveries interrupt.** Most implementations find something the ticket did not plan. Each one comes to the owner as widen / new ticket / record. "Record" is the least useful choice and the one most often misread.
3. **The language is too complex**, in the skills and in what they write to the owner.
4. **Wayfinder has no end.** A milestone is too big for one `implement-spec` run, so the owner invented "lanes" to split it. And after a spec is built, nothing checks that its user stories work.

Foresight's copy of Matt's skills is also 59 upstream commits behind, because it edited its copies and never tracked upstream again.

Two things work well and must stay:

- **Wayfinder**, the owner's preferred way to plan an app, with its work grouped into milestones.
- **A proxy model.** In one run, a second model that the owner talked to in broad terms drove wayfinder for them. It answered wayfinder's questions, and it checked wayfinder's work. Both helped.

`what-now` and `wait-what` are also worth keeping as they are.

## Goals

- The `zae` plugin in this repo becomes a whole stack that takes the owner from an idea to a merged pull request and then to a checked spec.
- Plain language in everything the skills write for people.
- One review per change, sized to the change.
- Discoveries handled without asking, except when they change what a milestone delivers.
- Large milestones split into several specs, each one `implement-spec` batch.
- A step after building that checks a spec's user stories and closes it.
- A proxy model can stand in for the owner in wayfinder.
- Support Claude Code and Codex CLI with the same skills. Both use T3 Code tools when available.
- In Claude Code, check the repo's language servers at the start of each session.
- Each skill records which upstream file it came from, and we can see upstream's later changes to it.
- Every change to a skill is tested: it fails before the change and passes after.

## Non-goals

- **Foresight and the FINsight repo do not change.** Other people use foresight, and the owner does not want to retrain them yet. A later move of FINsight onto `zae` is a separate project.
- No support for trackers other than GitHub. All of the owner's repos use GitHub issues, with native sub-issues and dependencies.
- pstack's principles (`poteto-mode` and the `principle-*` skills) are left out for now; the owner does not know them well yet. `unslop` already lives in `zae`.

## Anti-goals

This fails, even if every skill works, when:

- The owner is asked more questions per pull request than foresight asks today.
- A skill needs a setup step before it can be used.
- An upstream improvement lands and nobody can tell.
- Skills are long enough that the model skips parts of them. A skill that runs past about 200 lines is a warning sign.

## Constraints

- Plugins in this repo follow the layout in `CLAUDE.md` and must pass `./scripts/validate-plugins.sh`. `plugin.json` has no `agents` field.
- Copied text keeps its license. Matt Pocock's skills, superpowers, tstack and pstack are all MIT. Each license goes in `licenses/`, the same way `zae` does it.
- Two plugins that ship a skill with the same name both load. The owner has `mattpocock-skills` and `superpowers` installed, and the README should say to turn off any whose skills `zae` replaces.

## Approaches considered

**A. Start from Matt, pin, then fork one skill at a time (chosen).** Copy Matt Pocock's skills into `zae` unchanged, pinned to his latest commit, the way `unslop` is pinned today. Then change one skill per pull request: the first change to a skill turns it from a pinned copy into a fork that records the Matt commit it started from. Foresight is a source of ideas for each change, not of text. Chosen because every fork has one upstream line, so following Matt stays simple; because each step is small enough to review and test; and because the diff against Matt shows exactly what we changed.

**B. Start from foresight's text.** Copy foresight's skills, merge Matt's later changes in, then rewrite. It keeps foresight's lessons from day one, but every skill starts with FINsight-specific text to strip and two upstream lines to follow. A dry run on 2026-12-11 found 8 of foresight's 27 skills conflict with Matt's changes since. Rejected.

**C. Pin upstream and only add our own skills on top.** Updates would be free, but the wording, the review loop and the widen/ticket/record choice are in the upstream text. Rules on top that contradict it give the model mixed instructions. Rejected.

**D. Write new skills from scratch.** The plainest result, but the most work, and it loses what Matt and foresight learned. Rejected.

## The design

### The plugin

The stack goes into the existing `plugins/zae/`. What `zae` holds today stays: the picked `unslop` skill and our own `plain` output style. The plugin's description, keywords and README change from "hand-picked pieces" to the stack, and its version goes to 0.3.0.

```
plugins/zae/
├── .claude-plugin/plugin.json
├── hooks/                 # new: SessionStart skill list + language-server check
├── skills/<name>/SKILL.md # unslop (picked) + the forked skills below
├── output-styles/plain.md
├── licenses/
├── vendored.json          # picked components (unslop), as today
├── forked.json            # new: where each forked skill came from
└── README.md
```

### The skills

Every skill starts as a pinned copy of its upstream, and becomes a fork when it first changes. "Ideas from" names where a change's thinking comes from; no text is copied from foresight.

| Stage | Skill | Upstream | Changes planned | Ideas from |
|---|---|---|---|---|
| Plan | `wayfinder` | Matt | proxy; several specs per map; glossary and ADRs wait for the build; the `frontier` script | foresight, beads |
| Plan | `grill-with-docs` | Matt | Glossary and ADRs wait for the build, on a `grill/<slug>` branch | |
| Plan | `grilling` | Matt | One place for one thing: a question names what the code already has, and a second place beside it is an option only with its cost; proxy rules | |
| Plan | `domain-modeling` | Matt | ADRs named by milestone, with a Proposed/Accepted status | |
| Plan | `prototype` | Matt | While planning, on its own `prototype/` branch, with a verdict naming the parts to keep | |
| Plan | `research` | Matt | none planned | |
| Plan | `to-spec` | Matt | One spec per deliverable unit, in the effort's milestone; the first unit takes planning's branch; specs list the ADRs they put into practice; specs cover only what the code does not already do; a necessity test before the units are cut | foresight |
| Plan | `to-tickets` | Matt | The smallest set of tickets: what the code already does gets none, and each ticket names the modules it changes | foresight |
| Plan | `triage` | Matt | Sorts new issues, including those the discovery rule opens, into the right milestone and spec; the spec is told in a comment; asks before a placement changes what a milestone delivers | foresight |
| Build | `implement` | Matt | The discovery rule; sized review; builds on the branch the ticket's spec names | foresight |
| Build | `implement-spec` | Matt | the discovery rule; one spec per run; builds on the branch a spec names; finishes the spec: accepts its ADRs, reviews the whole branch, marks it ready | foresight |
| Build | `tdd` | Matt | Names zae's design and review skills on either host | foresight |
| Build | `diagnosing-bugs` | Matt | none planned | |
| Build | `codebase-design` | Matt | none planned | |
| Review | `code-review` (renamed `review` when it becomes a fork) | Matt | sized review | foresight |
| Review | `council` | tstack | The review skill handles the single-provider fallback | |
| Review | `receiving-code-review` | superpowers | Every finding ends fixed, pushed back or ticketed, and the reply lists each with its outcome; a ticketed finding has its issue opened under `origin:review` before the reply. Also a scope check, so a review that asks for more than the ticket does not grow the change unseen, even when the user says to do all of it *(owner's call: a busy person satisfies the review by default)* | foresight |
| Ship | `pr` | Matt | A short body, problem first; Tracking lines; the risk section only for a one-way door or a wide blast radius | tstack `file-pr` |
| Ship | `babysit-pr` | tstack | Outside T3 Code, waits for green checks unless Greptile or Macroscope reviews the repo; a person's review that requests changes holds the merge | |
| Ship | "full send" | Our own | A phrase `implement` and `implement-spec` act on: merge once the checks are green. Measured on 2026-12-15, tstack's `full-send` and `full-stop` as separate skills added nothing over these few lines | |
| Ship | `leaving-pr-comments` | tstack | none planned | |
| Look back | `retro` | Matt | none planned | |
| Close | `close-spec` | new | Below | |
| Helper | `what-now` | new | Map of `zae`'s skills, in place of Matt's `ask-matt` | foresight |
| Helper | `wait-what` | Matt | none planned | |
| Helper | `handoff` | Matt | Names skills the next session can use on either host | |
| Helper | `wizard` | Matt | none planned | |
| Helper | `writing-for-agents` | Matt | The line that makes what the agent writes for people plain | |

Every skill that writes for people also gets the plain-language line below when it becomes a fork.

Left out: Matt's `ask-matt` (replaced by `what-now`), `setup-matt-pocock-skills` (replaced by the hook and by the skills needing no setup), `grill-me`, `to-questionnaire` (it asks other people questions, and the owner works alone in these repos), `teach`, `improve-codebase-architecture`, and tstack's `sol-loop`, `takeover`, `modernize` and `catch-up`. Any of them can be added later the same way.

### Plain language

What a skill has the model write for people (messages, issues, pull requests) is written in plain language, to `zae:unslop`'s rules, and the skill says so in one line. `writing-for-agents` carries that line so new skills have it. A skill's own text is for an agent and is not held to `unslop`: writing for an agent and writing for a person are different goals, and `unslop`'s rules on whole sentences and metaphor pull against what makes a skill work. In zae's own skills we still prefer everyday words over made-up labels ("a discovery" rather than "an extra", "the ticket grows" rather than "widening"); `writing-for-agents` does not carry that as a rule, because three runs each of four cases showed no difference with it (10 of 12 without, 11 of 12 with). *(Owner's call, 2026-12-13, narrowing the first version, which held every skill's text to `unslop`.)*

### The discovery rule

When building a ticket turns up work it did not plan, the work ends up in the tracker, or fixed by `review` as a one-shot; the agent decides only how it gets done:

1. **Widen.** A user story in the ticket or its spec needs it, and it is part of this ticket's work. The agent builds it, adds it to the ticket as a new acceptance criterion (ticked once built), and comments on the spec with the criterion, the story it serves and the ticket. The pull request lists it under "Also built". Nobody is asked.
2. **New ticket.** A story needs it, but it is a piece of work of its own. The agent opens a ticket under the spec, with its criteria, and comments on the spec the same way. `implement-spec` builds it in the same run; `implement` leaves it for the next. Nobody is asked.
3. **New issue.** No story needs it. The agent opens an issue outside the spec, linked to the ticket, and carries on. A bug that looks like a one-shot fix, or a minor one, is held for `review`, which fixes it, opens the issue or lists it. Nobody is asked.
4. **Ask.** It changes what the milestone delivers: a story cannot be met as written, or meeting it needs a decision the spec did not make. The agent asks the owner (or the proxy) once, with its recommendation, and waits; the answer is commented on the spec.

There is no "record only" outcome. The spec's body stays as planned; what changed while building is in its comments, so `close-spec` reads both.

### Sized review

`review` runs once per pull request, after the work is done:

- **Small change**: one reviewer on the same model. It checks correctness, and that the change meets the ticket's acceptance criteria. Tickets keep their criteria, and the pull request ticks them. When the repo has written coding standards, the same reviewer checks those too. *(Builder's call, made in place of foresight's separate Correctness, Standards and Spec reviewers.)*
- **Large or risky change**: `council`, three reviewers from three model providers, each giving a score. When three providers cannot be reached and the host and caller permit it, review runs three reviewers on the current model, one each for correctness, the ticket and standards. The pull request names the model and explains the fallback. *(Builder's call.)* Council members default to the latest flagship model from each provider; naming them in `CLAUDE.md` is optional, not a setup step.

`review` fixes what must be fixed (bugs, unmet criteria, breaches of written standards; not smells or nits) and reviews only the fix's lines again, round after round, without asking the owner. The first round also looks for older bugs, in the files the change touches and the code they call. An older bug is fixed in the same pull request when it is a **one-shot**: one right answer in the docs or a test, a few lines, a test can prove it, in a file the change already touches or calls, and output or an interface changes only to match those docs or that test; at most two per pull request, each in its own commit and listed under "Also fixed". Any other older bug gets an issue; a minor one is only listed in the report, and what is cosmetic is dropped. Step 6 of the `review` skill says which is which. *(Owner's call: writing the issue cost as much as the fix, and a ticket depends on how bad the problem is.)* It stops when a round is clean, when a finding an earlier fix aimed at comes back, or after round 5; what is left becomes issues. Building something under rule 1 does not restart the review. *(The owner's call: a fixed two-round cap would have them approving each round.)*

Step 4 of the `review` skill says what makes a change large or risky. Anything else is small. *(Builder's call.)*

### Glossary and ADRs wait for the build

Today `grill-with-docs` and wayfinder's grilling tickets write `GLOSSARY.md` and ADRs straight onto the main branch while the idea is still being discussed, before anyone has decided to build it. A dropped idea leaves terms and decisions in the repo for something that does not exist. Keeping proposals as text in issues instead does not work either: an ADR is a file, and a glossary change reads best as a diff.

In `zae`, proposals live on a branch, and only reach the main branch with the code that uses them:

- **The exploration branch.** When wayfinder charts a map, it opens `wayfinder/<map>` and a draft pull request from it, assigned to whoever drives the map. Grilling tickets commit their glossary terms and ADRs there, and research tickets their notes; each ticket's answer links its commit. `grill-with-docs` about new work does the same on a `grill/<slug>` branch; about what the code already does, it writes as before. Prototypes never go on it.
- **A prototype is pointed to, not copied.** While planning, a prototype goes on its own branch, `prototype/<ticket>-<slug>`, and its ticket's resolution records the verdict: the answer, the branch, and the parts to keep, apart from the scaffolding. Specs and tickets that build on it name the branch and those parts; a snippet is copied only when prose would lose precision. `implement` and `implement-spec` read the branch before writing code, and building a part to keep differently goes through "ask". `review` checks the change against the parts to keep. The branches named in a milestone's specs and tickets are the ones to delete when the milestone closes. *(Owner's call: a pointer, not a copy, which also lists the branches to delete.)*
- **Status.** Every ADR carries `Status: Proposed` or `Accepted`. Planning writes them Proposed.
- **The branch becomes the first unit's.** `to-spec` hands the exploration branch and its draft pull request to the first deliverable unit, so every proposal lands on the main branch with unit 1, still Proposed. Later units read them there. The first unit's spec names the branch (`Branch:`), and `implement-spec` builds on it and reuses its draft pull request. Each spec lists the ADRs and terms it puts into practice, each under the first unit that does.
- **Each unit accepts its own.** A unit's spec lists the ADRs it puts into practice, and its pull request flips them to Accepted before it is reviewed and marked ready, after checking that the code does what each one decided. `close-spec` checks that they were.
- **A dropped unit** gets one small pull request that deletes its ADRs and removes its glossary terms, except those a later unit relies on, which move to that unit's spec. When it is the first unit, not merged yet, the deletion is committed to its branch and the branch goes to the next unit, since it carries every unit's proposals. `domain-modeling` holds the steps. This follows Matt's rule that `docs/adr/` holds only live decisions: an ADR the code no longer bears out is deleted, git keeps it, and a reason worth keeping goes in the closing comment or in the Considered Options of the ADR that replaces it. *(Owner's call.)* A map dropped before `to-spec` closes its exploration pull request unmerged, and nothing reaches the main branch.

ADRs are named by effort, so two efforts writing ADRs at once never collide: `docs/adr/<milestone>-<nnn>-<slug>.md`, ADR-0007-001 in prose, where `<milestone>` is the GitHub milestone's number, four digits, and `<nnn>` counts within it. A decision made outside any milestone uses `0000`; two unmerged branches that both pick the same `0000` number settle it when the second rebases. ADRs already in a repo keep their names. *(Owner's call.)*

`domain-modeling` keeps its rules for what a good term or ADR is; it takes the naming and the status line.

### Milestones and specs

A milestone groups one effort, and is opened first: wayfinder opens it before the map, and `grill-with-docs` before its first proposal, so the milestone's number exists for the first ADR. Its title is a short name for the effort, a few words of at most 40 characters, with no number or prefix; the destination, as a sentence, is the milestone's description. *(Owner's call: foresight's `E<n>` titles are not copied. Owner's call, 2026-12-14: titles had grown to sentences of 85 to 111 characters, and `conventions.md` still asked for `E<n>`.)* Inside it, the map stays what it is in foresight: an issue labelled `wayfinder:map`, whose decision tickets are its sub-issues. *(Builder's call: GitHub milestones cannot hold sub-issues, so the milestone cannot be the map itself.)*

`to-spec` cuts the destination into **deliverable units**, one spec each, and closes the map. The map's destination names an outcome, never a count of specs, and charting asks which parts the outcome includes, never how it splits. Work that a ticket's answer turns up past the destination is put to the owner as one question, redraw the destination or leave the work for an issue or a map of its own, and gets no ticket until they answer. To see drift, each ticket names the words of the destination it serves and the ticket it was found on; one that cannot quote the destination is past it. The map's Notes keep its origin's ask and the number of tickets charted, and `scripts/drift` reports when the tickets reach twice that number, or the destination changed without the owner's record; the session then asks the owner before it claims a ticket. *(Owner's call, 2026-12-15: a map had grown from one spec to three by deciding its own split, and by taking in new work as "another spec on this map".)* A unit stands alone on the main branch (merged by itself, the program still works), delivers something a user can run, use or see (a thin slice, never a layer on its own), and fits one pull request that can be reviewed in one sitting. The first unit is the smallest that delivers something real; later units build on it, with native blocked-by links between specs. Each spec lists only its own user stories, and its Out of Scope names the later units. *(Owner's call: specs describe what can ship, not only the final goal.)* Before cutting units, `to-spec` sorts each behaviour the destination needs against the code: already there, extend or new. Only extend and new become stories; what is already there is named in the spec's "What's already in place" and gets no unit. `to-tickets` does the same sort, names in each ticket the modules it changes, and merges tickets until the set is as small as it can be. *(Owner's call: specs and tickets had grown into rebuilding what the code already did.)* Then a **necessity test**: planning's decisions are enough to solve the problem, but not all of them are needed. A sub-agent with a fresh context gets only the problem and the extend and new behaviours, and returns each as keep, weaken, merge or cut; what guards against lost or wrong data is always kept. Cuts go to the user in `to-spec`'s one question, before any spec is written, and an agreed cut is recorded in Out of Scope with its reason. *(Owner's call: the map is where the work widens, and this is the first place it narrows.)* This replaces lanes.

**A ticket lands where its spec lands.** A spec has one branch and one pull request into the main branch. `implement-spec` builds every ticket on it. `implement`, run on one ticket, builds on the branch the spec names, reviews that ticket's changes and pushes; it changes nothing else about the spec. **Only `implement-spec` finishes a spec**: it skips the tickets that already landed, accepts the ADRs, reviews the whole branch and marks the pull request ready, even when every ticket landed one at a time. *(Owner's call: one skill holds the finishing steps, and `implement` stays close to Matt's.)* A ticket with no spec (an issue `triage` marked ready for an agent, say) needs none of this: `implement` builds and reviews it on the branch it is run from.

Because a whole spec is one pull request, CI runs once per spec rather than once per ticket, and two milestones in progress meet on the main branch one spec at a time. **Epic branches** (tickets merging into an `epic/<name>` branch, with the milestone closed by one merge into `main`) were considered for the same two problems and rejected: several specs per map solves them without long-lived branches, and long-lived branches move every conflict to one large merge at the end.

### How far the build goes

`implement` and `implement-spec` take a ticket or spec to a **ready** pull request: reviewed, then watched with `babysit-pr` until the merge gate below passes, and reported ready. They do not merge. `full-send` is the opt-in to merge: the owner (or the proxy) says "full send" and the same work goes on to the merge. A proxy driving a whole milestone would usually say it.

The merge gate, from tstack, on the latest commit:

- Every change in the diff has proof: a test, a run, or a screenshot.
- The repo's **required** checks are green. When the repo marks no checks as required, every check must be green.
- Review bots have finished, and each finding is fixed, or answered with a written reason and resolved. CodeRabbit is advisory and never waited for.
- No human review still requests changes. When a person asks for more than the ticket, the owner is asked whether to build it, ticket it or leave it out; a bot that asks for more is turned down without asking.
- The branch is up to date with the default branch, and GitHub reports it mergeable. Right before merging, fetch and check again; never merge a branch that is behind, or one whose base gained commits touching its files since the last green run.

Merges use the repo's own method and go through branch protection, never `--admin`. With a merge queue or auto-merge, the session stays until GitHub reports the merge.

### `close-spec`

Run after a spec's tickets are merged. It:

1. Reads the spec's user stories, and its comments for criteria and decisions added while building.
2. For each one, gets evidence that it works in the real app: a test that exercises it, a command run, or a screenshot. It runs the app where it can.
3. Writes a table on the spec: story, result, evidence.
4. Asks the proxy or the owner to sign off. On sign-off it closes the spec. A failing story becomes a new ticket in the same milestone, and the spec stays open.
5. Closes the milestone when its last spec closes, then offers to delete the `prototype/` branches its specs and tickets name.

As built: a command run counts before a screenshot, and a test run counts only when the app cannot be run. Reading the code, a closed ticket and a green test suite are not evidence. An ADR the spec lists that is still Proposed is a failing row. A story with no evidence is "not shown" and goes to the owner with the sign-off question. Sign-off given in advance counts only when every story works.

### The proxy

The owner can talk to a second model in broad terms and let it drive wayfinder. The proxy:

- **answers wayfinder's questions** for the owner, including grilling tickets;
- **checks wayfinder's work**, and can send a resolved ticket back when its answer is weak;
- **signs off** in `close-spec`.

**The proxy is whoever started the session.** The skills do not know or care how the proxy reaches them. In the run that worked, it was another T3 Code thread. It could also be a parent Claude Code session running wayfinder in a subagent, or a remote task (a Fargate task, say) driving a session. So the skills never build a channel. They follow three rules:

1. **Ask your caller.** When a human started the session, ask the human with the harness's question tool. When an agent started it (a parent session, another thread, a remote task), put the questions in the session's reply, or report back to the caller, and stop there until the answer arrives. Never answer your own question.
2. **Make each question stand alone.** It names the ticket, the options, and the recommendation, because the proxy may not have seen the rest of the session.
3. **Keep the owner's decisions for the owner.** The map's Notes list anything only the owner may decide. The proxy brings those to the owner; the skill marks such a question "for the owner" so the proxy knows.

Wayfinder's rule that "the agent never answers for the human" becomes: the human or the proxy answers, never the agent working the ticket. The same rules apply to the discovery rule's "ask" in `implement` and `implement-spec`, and to the sign-off in `close-spec`.

### Conventions

`zae` carries one set of working conventions, taken from foresight and trimmed. They replace the `zstd` plugin, whose conventions are older; `zstd` is retired once `zae` carries them.

- **Titles.** A commit subject and a pull request title are `type(area): Plain sentence`: the sentence says what is true after the merge, starts with a capital and has no full stop. Seven types: `feat`, `fix`, `docs`, `test`, `refactor`, `perf`, `chore`. A `!` after the area marks a change the reader must act on. No gitmoji: a leading emoji makes git-cliff, release-please, semantic-release and commitlint skip or reject the commit (git-cliff 2.14.2 skipped both emoji forms in a test on 2026-12-12), and the emoji repeats the type.
- **Merging.** Every pull request is squash-merged; its title is the commit subject and its body the commit body.
- **Pull request body.** Summary (its first paragraph is the changelog entry), Evidence, and a Tracking section naming the milestone, spec and ticket. `pr` writes it.
- **Changelog.** Generated from git by git-cliff; no changelog file is committed. `zae` ships a `cliff.toml` and a `changelog <range>` script; the script uses the repo's own `cliff.toml` when it has one, and the plugin's otherwise. No repo needs setting up. As built: with no range it prints what merged since the last tag; a body that opens with `Closes #n` or is GitHub's list of squashed commits gives no false summary; a `!` title is marked "Needs action"; git-cliff runs through `uvx` when it is not installed. The rule to run it is in `conventions.md`.
- **Labels.** `family:value`, declared in the plugin's `labels.json`: `triage:` (needs-triage, needs-info, ready-for-agent, ready-for-human, wontfix, parked), `wayfinder:` (map, research, grilling, prototype, task) and `origin:` (review, retro). A repo lists its own `area:` labels in a small file the sync script reads; without the file, only the shared labels are made. A `labels` script shows what a repo lacks, and with `--apply` creates, renames in place and never deletes. A skill that needs a label runs it first. As built: the repo's file is `docs/agents/labels.json`, in the shape of the plugin's; the rule to run the script is in the references the hook points at (`conventions.md`, `triage-labels.md`, `issue-tracker.md`), not in each skill; the renames are the six `triage:` labels from their names without the family.
- **Issue types.** GitHub's native types: Epic (a milestone's overview issue), Feature (a spec), Task, Bug, Chore. A milestone has a short name and no `E<n>` prefix (see "Milestones" above).

The hook points to these conventions, so every session has them without loading the whole text. Daily checks like foresight's tracker check are left out for now; they could come later as a reusable workflow.

### Living beside foresight

Foresight is enabled at user level today. `zae` is enabled at user level in its place, and foresight comes off the user level. FINsight's own `.claude/settings.json` already turns foresight on, so FINsight keeps it without any edit. In a repo whose settings enable foresight, `zae`'s hook prints nothing, so foresight's hook and skills lead there. *(Builder's call.)*

### The SessionStart hook

At `startup`, `clear` and `compact`, the hook prints:

1. The skill list, grouped by stage, and the rule to check it before acting, as foresight's hook does. When a skill only the user can start fits the request, the session does not do its work by its own habits: it tells the user the command to type and stops. *(Owner's call, 2026-12-14: measured, a softer rule left the session building a ticket itself, outside `implement`.)*
2. **Where the conventions and the tracker are**: one line each, with the absolute path under `${CLAUDE_PLUGIN_ROOT}` of the reference file. This is what Matt's skills mean by "the issue tracker should have been provided to you", so they need neither `setup-matt-pocock-skills` nor a fork to drop it. A repo that already has `docs/agents/issue-tracker.md` from an earlier setup gets that path instead.
3. **Where the work stands**, as beads' `bd prime` does: this branch's pull request, its ticket and spec, and the next ready ticket in that spec, so a new session picks up without asking. Foresight's hook already prints the first three. *(Built, measured and left out, 2026-12-14: asked where the work stands and which ticket is next, a session answered right in 3 of 3 runs with the section and in 3 of 3 without it, since it looks the pull request and the tickets up itself either way. The section cost two GitHub calls at every session start and saved none.)*
4. **The tool check.** In Claude Code, the hook looks for project files (`Cargo.toml`, `pyproject.toml`, `package.json` with TypeScript, `go.mod`, and so on). For each language found, it checks that the matching plugin from `claude-plugins-official` (`rust-analyzer-lsp`, `pyright-lsp`, `typescript-lsp`, `gopls-lsp`, ...) is enabled and its server is on `PATH`. On both hosts it checks `git-cliff` in a repo with tags. It lists what is missing and the command that fixes it. As built: four languages (Rust, Python, TypeScript, Go), found at the repo root or one folder down; a plugin counts when it is enabled and installed, from any marketplace; `git-cliff` counts as present when `uvx` is, since the `changelog` script falls back to it; when nothing is missing the hook prints nothing about tools; the session is told to pass the list to the user once and to install nothing itself.

The hook reports and never installs: installing touches the network and the owner's settings, which a hook should not do on every session start. It must never fail a session: a slow or failed check reads as "not checked" and the hook exits 0.

### The `frontier` script

Wayfinder, `implement-spec` and `triage` all need the frontier: the open, unblocked, unclaimed tickets under a map or spec. Today each skill describes the `gh` calls for it in prose. In `zae`, a shared script does it, after beads' `bd ready` and `bd update --claim`:

- `frontier <map or spec>` prints the takeable tickets as JSON.
- `frontier <map or spec> --claim` claims the first one by assigning it, and prints it.

It can be tested, and `--claim` settles two sessions claiming the same ticket: the login that sorts first keeps it. It does not use fewer GitHub API calls than the prose: wayfinder's prose already lists the frontier in one call, and `--claim` makes three (list, assign, read back). Measured on `wayfinder/next-ticket`, the right ticket was claimed 3 of 3 times with the script and 3 of 3 without. So far only `wayfinder` runs it.

The frontier is only as true as the blocking links, and a ticket's work can grow after the links are made. When it does (another prototype round, a wider research question), the `wayfinder` session that holds the ticket links every open ticket that now waits on it, then and there. Saying "better taken after" in prose left both waiting tickets on offer in 10 of 10 runs (#55).

Skills never need a setup step. A skill that needs a label or a milestone creates it the first time, and creating it again does no harm.

### Scripts work wherever the plugin is installed

Foresight's skills name their scripts by a path inside the FINsight checkout (`.claude/plugins/foresight/scripts/tick-criteria.py`), and its scripts find the repo by counting folders up from themselves (`Path(__file__).parents[4]`). Both only work when the plugin sits at that exact place in that one repo. Installed from a marketplace, the plugin lives in Claude Code's plugin cache, and every such path is wrong.

In `zae`:

- **A script lives with the skill that runs it**, in `skills/<name>/scripts/`. A script that several skills share lives in the plugin's `scripts/`.
- **A skill names a script relative to its own folder.** Claude Code gives the skill's base directory when it loads the skill, and the skill tells the model to run the script by its absolute path under that directory, the way tstack's `babysit-pr` runs `scripts/pr-wait`. A shared script is `../../scripts/<name>` from the skill's folder.
- **Hooks use `${CLAUDE_PLUGIN_ROOT}`.**
- **A script finds the repo it works on from the current directory** (`git rev-parse --show-toplevel`), and its own files from its own location. It never counts folders up from itself to reach the repo.
- **A check enforces it.** `validate-plugins.sh` fails on any `.claude/plugins/` path in a skill, and on `parents[` used to find a repo in a script. Each script's tests run it from a copy of the plugin outside any repo, against a temporary repo.

### Tracking upstream

`scripts/zae-vendor.py` already pins components (`add`, `update`, `check`, `status`). It grows forks:

- `fork <skill>` turns a pinned copy into a fork. Its record moves from `vendored.json` to `forked.json` and keeps the upstream repo, path, commit and license.
- `status` lists, per fork, the upstream commits since its recorded commit that touched its path, with links.
- `merge <skill>` brings upstream's changes in with a three-way merge per file: the recorded commit is the base, upstream's HEAD is theirs, our file is ours (`git merge-file`). A clean merge is written as is; a conflict is written with markers for a person or agent to settle. The recorded commit then moves to upstream's HEAD. Nothing is committed for you.
- `check` keeps hashing pinned copies, and does not hash forks, since we edit them.
- `add` and `update` copy a `NOTICE` that stands beside the upstream's license into `licenses/`, and the record names it (`notice_file`). Apache-2.0 says a copy has to carry it; `anthropics/rattle` is the first such upstream.
- `--plugin <name>` picks the plugin the script works on, so that a plugin beside `zae` can pin and fork too; `check` with no plugin named covers every plugin that has records. The `antt` plugin is the first: its skill is a fork from `anthropics/rattle`.

### The order of work

1. **Pin.** One pull request copies the skills in the table from Matt, tstack and superpowers into `zae`, unchanged, with `zae-vendor.py add`. `zae` goes to 0.3.0. The README says to turn off the `mattpocock-skills` plugin, so the same skills do not load twice.
2. **Build the tooling**: `fork`, `merge` and the new `status`; the lint; the test setup below.
3. **One change per pull request**, each a single behavior in one or more skills, tested as below. The first is the hook's tracker and conventions lines (above): Matt's planning skills expect `setup-matt-pocock-skills` to have written `docs/agents/issue-tracker.md`, and without it `wayfinder` falls back to issues kept in local Markdown files. With the hook providing it, those skills stay pinned.
4. **New pieces**: the rest of the hook, `frontier`, `labels`, `changelog`, `close-spec`, `what-now`; `zstd`'s retirement.

### Testing

Four layers, cheapest first:

1. **Static, on every pull request in CI.** `validate-plugins.sh`; `zae-vendor.py check` (pinned copies equal upstream, every fork has a record); a lint that fails on `.claude/plugins/` paths and on `parents[` in scripts, fails when a skill names a skill that does not exist, and warns past about 200 lines.
2. **Scripts and the hook, with pytest, on every pull request.** Each script runs from a copy of the plugin outside any repo, against a temporary git repo. The hook runs against small sample repos: one with a `Cargo.toml` must print the `rust-analyzer-lsp` hint, and one where `gh` fails must still exit 0.
3. **Behavior, with `claude plugin eval`** (Claude Code 2.1.341 has it). Each changed skill gets cases in `plugins/zae/evals/<skill>/`: a prompt, a sample repo, and graders that say what should happen ("a discovery no story needs becomes a new issue, and nobody is asked"). The eval compares runs with and without the plugin. For each change: write the case, run it against the pinned upstream skill and see it fail, change the skill, see it pass. Keep a few cases for behavior we keep, so later changes do not break it. Each case is a full Claude run on the owner's account, so these run when a skill changes, not on every push.
4. **For real.** Skills that create issues, milestones and pull requests (`wayfinder`, `triage`, `frontier`, `close-spec`, `full-send`) are tried in a throwaway GitHub repo where they may open and close issues freely, and then in the owner's own repos.

## Related project: `zeroae/actions` and the `ci` skill

Setting up GitHub workflows in a repo today means pointing the agent at another project to copy from. A separate project fixes that, after the core of `zae` (pinning, the hook, the conventions, the first skill changes), because the conventions decide what its checks enforce:

- **`zeroae/actions`**, a new **public** repo, so public and private repos can both call it (a public repo cannot call a private repo's reusable workflow). It holds what is the same everywhere: reusable workflows (pull request title check, release notes with git-cliff, label sync, perhaps Claude code review) and composite actions for repeated steps (install git-cliff, set up uv or Rust). Versioned with tags (`@v1`). It uses `zae`'s `cliff.toml` and `labels.json` as its defaults. Nothing secret lives in it.
- **A `ci` skill in `zae`** looks at a repo (languages, existing workflows, tags and releases), proposes the callers that fit, adapts what differs per repo (test commands, versions, deploy steps), and opens a pull request. Run again, it reports drift from the templates.
- Its templates are worked out from the workflows that already run in zae-limiter, zae-tunnel and foresight. It gets its own design when it starts.

## Left to the builder

- How `close-spec` gets evidence for a story in a repo with no runnable app.
- The hook's exact list of project files per language.
- The order of the changes after the first, and how each is split into pull requests.
- The text of each skill, within the rules above.
