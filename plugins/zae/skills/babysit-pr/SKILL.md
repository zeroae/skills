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
- **Outside T3 Code:** Run `scripts/pr-wait <pr> [--repo owner/name] [--until ready|green|any-change]`
  from this skill's directory (exit 0 = ready/merged, 1 = needs action, 2 = bad
  input or a fault of the setup, which the line names: it says nothing about the
  PR, so fix it and start again). Pass `--until green` unless Greptile or
  Macroscope reviews this repo's pull requests: the default, `ready`, waits for
  one of them.

`pr-wait` stops with `no CI checks on <sha>` when 60 seconds pass without one.
Find out whether CI runs for this PR: the triggers and filters of the
workflows, and the checks that other recent PRs got.

- **No CI runs for it:** the checks count as green. Then look for Greptile or
  Macroscope in the repo's config files, its README and contributing docs, and
  the reviews on recent PRs. When one reviews this repo, the PR is ready only
  after its review of this head: unless the line already says it is `done`,
  watch with `--until any-change` until it is.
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
  hold a merge on it.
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
