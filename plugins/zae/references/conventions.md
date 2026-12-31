# Conventions

How work is named, merged and labelled in repos that use zae. A repo's own
`CLAUDE.md` wins where it says otherwise.

## Commit and pull request titles

```text
type(area): Plain sentence
```

- `type` is one of `feat`, `fix`, `docs`, `test`, `refactor`, `perf`, `chore`.
- `area` names the part of the repo the change is about. When the repo has `area:` labels, use one of their names.
- The sentence says what is true after the merge. It starts with a capital and has no full stop: `The hook exits 0 when gh fails`, not `fix hook`.
- Put `!` after the area (`feat(api)!:`) when a reader must act on the change: a break for whoever uses what it changes, or something hard to undo.
- No emoji. A leading emoji makes changelog and release tools (git-cliff, release-please, semantic-release, commitlint) skip or reject the commit.

## Merging

Every pull request is squash-merged. Its title becomes the commit subject,
and its body or the branch's commit messages the commit body, as the repo's
squash setting says. Write all three for someone reading `git log` a year
from now.

## Pull request body

1. **Summary.** The first paragraph is one or two plain sentences on what
   the change gives its users. It is the changelog entry. After it, what a
   reviewer needs: the smallest diagram, diff or tree that shows the change.
2. **Evidence.** What proves it works: the tests, each shown failing once
   before the change, and any other run, with counts. Say what did not run,
   and why.
3. **Tracking.** One line each: `Milestone:`, `Spec:`, `Ticket:`, naming the
   issue by number and title, or `none`.

Start the body with `Closes #<ticket>`, one line for each ticket or issue the
merge finishes.

### Closing words

A closing word is any form of `close`, `fix` or `resolve` in front of an issue
number. GitHub acts on one in a pull request's title or body and in a commit
message, and closes that issue at the merge. Closing words are for tickets. A
spec is named on the `Spec:` line of the body, and as `Spec #<n>` in a title or
a commit message: it stays open after the merge, until `close-spec` has the
evidence and the owner's sign-off.

## Changelog

No changelog file is committed. Release notes come from git history: the
titles above, grouped by type, with each Summary's first paragraph.

To write release notes, or to say what changed since a version, run
`../scripts/changelog` (the path is from this file's folder) from inside the
repo. It prints what merged since the last tag; `../scripts/changelog
v1.2.0..HEAD` prints a range, and `--tag v1.3.0` puts it under that version's
heading. It needs no setup: a repo with its own `cliff.toml` gets that, any
other gets zae's. Give its output as it is: do not reword the entries, and do
not write them to a file in the repo.

## Labels

Labels are `family:value`.

| Family | Values | Use |
|---|---|---|
| `area:` | per repo | The part of the repo an issue is about. Each repo names its own. |
| `triage:` | `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`, `parked` | Where an issue stands. See `triage-labels.md`. |
| `wayfinder:` | `map`, `research`, `grilling`, `prototype`, `task` | A wayfinder map and its tickets. |
| `origin:` | `review`, `retro` | An issue opened from a review finding or a retro. |

Before you put a label on anything in a session, run `../scripts/labels --apply` (the path is from this file's folder), from inside the repo. It makes every label above that the repo lacks, with its colour and description, renames an old name such as `needs-triage` in place, and deletes nothing. Without `--apply` it prints what the repo lacks. A repo lists its own `area:` labels in `docs/agents/labels.json`, in the shape of zae's `labels.json`; the script makes those too. In a repo with its own `docs/agents/triage-labels.md` the script leaves the `triage:` labels out: that file names the repo's triage labels. Do not make a label with `gh label create` by hand.

## Issue types and milestones

Use GitHub's native issue types:

| Type | For |
|---|---|
| Epic | A milestone's overview issue |
| Feature | A spec |
| Task | A ticket: one piece of work |
| Bug | Something broken |
| Chore | Upkeep with no change in behavior |

Set the type after creating the issue:
`gh api -X PATCH repos/<owner>/<repo>/issues/<n> -f type=<Type>`.

A milestone groups one effort's work. Its title is a short name for the
effort: a few words, at most 40 characters, such as "Multi-currency report".
It carries no number or prefix (`E4`, `#4`): GitHub numbers milestones
itself. The destination, written as a sentence, is the milestone's
description, never its title.

## Assignment

Work is assigned to whoever drives it (`@me`: the `gh` account, the owner's
even when a proxy drives), when the work starts. Until then an issue is
unassigned, and for a ticket that means free to take: the assignee is the
claim.

| What | Assigned when |
|---|---|
| Wayfinder map | `wayfinder` creates it |
| Wayfinder ticket | a session claims it, before any work |
| Spec | `implement-spec` starts it |
| Spec ticket | `implement` or `implement-spec` starts it, before any work |
| Pull request | it is opened: `gh pr create --assignee @me`; no reviewers requested |
| Issue from a discovery or from `triage` | never by the skill that opens it; whoever later takes it assigns it |
