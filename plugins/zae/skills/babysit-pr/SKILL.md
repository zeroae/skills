---
name: babysit-pr
description: Monitor a pull request through review and CI. Use when the user asks to monitor, watch, or babysit a PR.
---

# Babysit PR

## Waiting

Never write your own polling or `sleep` loop. Use one watcher per PR:

- **In T3 Code:** Handle current checks and comments first, then call
  `watch_pull_request` and end your turn. Call `unwatch_pull_request` before
  handing off, blocking, or asking the user a question.
- **Outside T3 Code:** Run `scripts/pr-wait <pr> [--repo owner/name] [--until ready|green|any-change] [--handled <bot>]`
  from this skill's directory. Pass `--until green` unless Greptile or
  Macroscope reviews this repo's pull requests: the default, `ready`, waits for
  the review of each one that it expects on this PR. Run it without a pipe,
  which would replace its exit code: after `| tail`, `$?` is the code of `tail`.

What `pr-wait`'s exit code means depends on what you wait for. Its last line
says which of these it was:

| Exit code | `--until green` | `--until ready` | `--until any-change` |
|---|---|---|---|
| 0 | its checks passed; the PR merged | its checks passed, every expected review bot reviewed it, no thread is unresolved and no person requests changes; the PR merged | an event came, which is no sign that the PR can merge; the PR merged |
| 1 | a check failed; a required check never appeared; no CI check appeared; the branch conflicts with its base; the PR closed; GitHub gave no answer | a check failed; a required check never appeared; no CI check appeared; a review bot's check failed, was cancelled or ended without a review, unless `--handled` counts its review; a bot's review never came; the branch conflicts with its base; a thread is unresolved; a person requests changes; the branch is behind its base; the PR closed; GitHub gave no answer | the PR closed; GitHub gave no answer |
| 2 | a fault of the setup, which says nothing about the PR | a fault of the setup, which says nothing about the PR | a fault of the setup, which says nothing about the PR |

After exit code 2, fix what the line names and start again.

Some of its lines need you:

- `required check never appeared` (the base branch requires it, and nothing else
  ran for 15 minutes): compare the name with the jobs in the workflows, and the
  workflow's path filter with the PR's files. Fix it in this PR when the PR
  caused it. Otherwise leave the PR unmerged and tell the user the check, the
  cause, and what they can do.
- `<bot>'s review check failed`, `was cancelled`, `timed out`, `went stale`, `was
  skipped` or `ended neutral`: open the link.
  - **The bot did review** (Greptile fails its check for a score below the
    team's limit): handle its findings as below. A push that fixes them brings
    the next review, so wait for that one with `--until ready`. When nothing
    needed a push, run `--until ready --handled <bot>`: the review counts in
    spite of its check, and the wait goes on for everything else. Repeat each
    `--handled` on later runs, and leave it out after a push. When it still stops
    for that check, the bot left no review of this head: go on below.
  - **The review did not take place**: ask for one in a PR comment
    (`@greptileai review`, `@macroscope-app review`), once for each head. Run
    `pr-wait` with `--until any-change`, limited to 15 minutes (`timeout 15m`,
    exit code 124), again after each event, until the bot's review comes. It is
    then a bot that did review, as above.
  - **The bot cannot review** (a spending limit, say), or the review you asked
    for did not come: leave the PR unmerged, and tell the user the bot, its
    reason, and what they can do.
- `green on <sha>`: the checks passed. When the line names a Greptile or
  Macroscope that is not `done`, wait with `--until ready` before merging.
  Unresolved threads, `changes requested` and `BEHIND` in it hold the merge too.
- `<bot> has not reviewed`: ask that bot for a review with the comment above,
  once, and run the same `pr-wait` again. When the line comes again, leave the PR
  unmerged and tell the user.
- `no review bot answered`: look for Greptile or Macroscope where the list for
  "No CI runs for it" below says. When neither reviews this repo, run `pr-wait`
  with `--until green`. When one does, take the line as `<bot> has not reviewed`.
- `changes requested by <name>`, also in a `green` line: that person holds the
  merge, by the rule under "Base branch and merge".
- `still running ... after 30 minutes`: open the link. Keep waiting for a slow
  check; tell the user about a stuck one.
- `older events are not replayed`: read the PR's comments, reviews and threads
  yourself, once.
- `could not be compared`: run `git fetch`, and compare the files that the base's
  new commits touch with this PR's.

`pr-wait` stops with `no CI checks on <sha>` when 60 seconds pass without one.
Find out whether CI runs for this PR: the triggers and filters of the
workflows, and the checks that other recent PRs got.

- **No CI runs for it:** the checks count as green. Then look for Greptile or
  Macroscope in the repo's config files, its README and contributing docs, and
  the reviews on recent PRs. When one reviews this repo, the PR is ready only
  after its review of this head: unless the line already says it is `done`,
  wait for that review as for one you asked for. Then run `--until ready`, and
  go by its line as by a `green` one.
- **CI should have run, or you cannot tell:** run the same `pr-wait` once more.
  When the line comes again, stop there: leave the PR open and unmerged, also
  after "full send", and tell the user that its tests never started, where you
  looked, and what they can do.

If a wake needs no action, end your turn silently (never post "still waiting").
If watching fails on GitHub rate limits, check
`gh api rate_limit --jq .resources.graphql` and use REST endpoints
(`gh api repos/<owner>/<repo>/pulls/<n>` and `.../commits/<sha>/check-runs`)
when GraphQL is low.

## Reviews and CI

- Act only on checks and comments newer than the latest push. Verify every bot
  finding against the code before changing anything, and separate real breaks
  from CI flakes.
- Read `.macroscope/check-run-agents/*.md` if present before replying to
  Macroscope findings.
- CodeRabbit is advisory: fix real bugs it catches, but never wait for it or
  hold a merge on it, unless the base branch requires its check.
- Dismiss false positives or low-value asks with a written reason and resolve
  the thread (`leaving-pr-comments`).
- Keep the PR small: prove each fix, keep a permanent test only if it clears
  the repo's testing bar, and prefer deleting or narrowing code. If review
  fixes start growing the PR meaningfully, stop immediately and check with the
  user.

## Base branch and merge

- Run `git fetch` and check the base before calling the PR ready or merging
  (`watch_pull_request` alerts on conflicts, not `BEHIND`). Update the branch if
  `BEHIND`, `DIRTY`, or if new base commits touch this PR's files.
- Update it in your checkout:
  1. Save the PR's own change outside the repo:
     `git diff origin/<base>...HEAD > <file>`.
  2. `git merge origin/<base>`. You may rebase instead when
     `git rev-list --merges origin/<base>..HEAD` prints nothing: a rebase drops
     the edits made in merge commits, without a conflict and with exit code 0.
  3. Before you push, run the diff of step 1 again and compare the two. Line
     numbers and context may shift; explain every other difference (a conflict
     you resolved, say), or repair it. When you can do neither, or the PR and
     its base contradict each other, stop without pushing and tell the user.
- If another PR makes this one obsolete, unwatch, report it, and ask before
  closing unless closure was authorized.
- Merge only if explicitly requested; otherwise unwatch and report that the PR
  is ready.
- A person's review that requests changes holds the merge until that person
  approves or dismisses it, even after you made the change and resolved the
  thread, and even when GitHub would allow the merge. Check `reviewDecision`
  and the latest review of each person right before merging. While one stands,
  stop and tell the user whose approval the PR waits for.
- A request for more than the ticket asks (the sort is in
  `zae:receiving-code-review`) is not built here. Who asked settles the rest:
  - **A bot**: you decide. Turn it down with the reason, resolve the thread,
    and carry on, to the merge when one was asked for.
  - **A person**: the user decides, also when they are not watching. Fix the
    rest, reply that the user will decide, and leave that thread unresolved.
    End your message with one question to the user: build it here, give it a
    ticket of its own, or leave it out, with the one you recommend and why.
