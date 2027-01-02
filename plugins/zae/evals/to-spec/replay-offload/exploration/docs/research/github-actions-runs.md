# What GitHub allows for retries, logs and finding a run

Research for [issue 3](https://github.com/zeroae/gh-offload/issues/3), read on 2027-01-01. Source links are pinned to the commit that was read. "Run" and "job" are GitHub's words here: an **Offload** is one run, and a **Piece** is one job of it. Nothing was tried on GitHub for this note.

## Answers

1. **Retry after the branch is gone: not promised.** Failed jobs can be re-run for 30 days, at most 50 times, on the same commit. `actions/checkout` asks for the commit by its SHA and doesn't need the branch. But GitHub doesn't say how long it keeps a commit that no branch holds. Until a trial shows otherwise, keep the Offload branch for as long as retry must work.
2. **Logs: when a step ends, or once it has printed 2 MB.** The documented endpoints don't say when a log is ready. Users report that a finished step's log can be read while its job still runs, and a job's whole log once the job ends. A later look found that a running step's log can be read in blocks of 2 MB ([live output](live-output.md#route-1b-the-running-steps-log-in-blocks-of-2-mb)). `gh run view --log` is stricter: it waits for the whole run.
3. **Finding the run: no stated delay, and one push can start none or several.** Each workflow file that matches the push starts its own run. Look for the run by commit, event and workflow path, and give up after a set time.
4. **Rate limits: enough for 256 jobs, but not through `gh run watch`.** Polling the run and its jobs takes 4 requests. Every 15 seconds that is 960 an hour, out of 5,000 that the user's tools share. `gh run watch` can spend all 5,000 in about 19 refreshes.
5. **Size: 256 Items fit if they are short.** The limits to design for are 500 KB for the workflow file, 256 jobs for the matrix, and 21,000 characters for a `run` block. No separate limit was found for services or labels. An Item that contains `${{` is not a plain value.

## Retry

- "You can re-run a workflow run, all failed jobs in a workflow run, or specific jobs in a workflow run up to 30 days after its initial run." ([docs][rerun-intro])
- A re-run uses "the same `GITHUB_SHA` (commit SHA) and `GITHUB_REF` (git ref) of the original event", and the privileges of whoever started the run first. ([docs][rerun-sha])
- The limit is 50 re-runs, full and partial together. Re-running failed jobs also re-runs the jobs that depend on them; jobs that aren't included keep their outputs. ([docs][rerun-max])
- The run itself must still exist. Since 2026-10-01, runs are deleted with their logs at the end of the repo's retention period: 90 days by default, and as low as 1 day. ([docs][retention]) A repo set below 30 days has a shorter retry window.
- "You can't re-run a workflow run, or any of its jobs, while the workflow is disabled." ([docs][rerun-disabled]) The API also has a workflow state `deleted` ([REST][get-workflow]). The docs don't say whether a workflow whose only branch is gone gets that state, or whether it blocks a re-run.

**The checkout.** With default inputs, `actions/checkout` takes the event's ref and SHA ([source][co-input]) and fetches `+<sha>:refs/remotes/origin/<branch>` ([source][co-refspec]). The branch name is only a local label, so a missing branch doesn't fail the fetch. The server must still have the commit and hand it out by SHA.

**How long the commit lasts.** No source gives a time. GitHub says that commits dropped from a branch "may still be accessible" by their hash ([docs][sensitive]), and that recovering one "only works if the previous commit still opens on GitHub" ([docs][recover]). Both say "maybe", and neither is about fetching with git.

**What `gh run rerun` adds.** It posts to `rerun-failed-jobs` and shows GitHub's message on a 403 ([source][gh-rerun]). Before that, it fetches the run and then the workflow by its id, and stops if either fails ([source][gh-getrun]). Calling the REST endpoint directly avoids the dependence on the workflow lookup.

Pushing the branch again to restore it is a new push, so it can start a second run.

## Logs

| What | While the step runs | Step ended, job still runs | Job ended, run still goes | Run ended |
| --- | --- | --- | --- | --- |
| [One step's log][rest-step-log] | 404 until it holds 2 MB, [observed](live-output.md#route-1b-the-running-steps-log-in-blocks-of-2-mb) | works, reported | works, inferred | works, reported |
| [One job's log][rest-job-log] | 404 until it holds 2 MB, observed | 404 until it holds 2 MB, observed | works, reported | works |
| [The run's archive][rest-run-log] | 404, reported | 404, reported | 404, reported | works |

- The REST docs describe the three endpoints and their one-minute download links, but not when a log becomes readable.
- "Reported" means tests by outside users, not a statement by GitHub: [2024-03][d-cunla] for jobs and runs, [2026-11-12][d-step] and [2026-12-21][d-dec] for steps. The November test found a step's log about 15 seconds after the step ended. Both step tests used public repos; the November author says that private repos and self-hosted runners were not tried.
- The step endpoint is new. It returned 404 for everyone until early November 2026 ([issue][step-issue]).
- So a long test command that is one step shows nothing through the API until it ends or has printed 2 MB. The runner does send live lines to GitHub, over a websocket of its own ([source][live-feed]), but the REST docs offer no endpoint to read them.
- `gh run view --log` refuses while the job runs, and also while the run does, even with `--job` for a job that has ended ([source][gh-view]). `gh run watch` shows states of jobs and steps, never log lines; [log streaming][gh-3484] is an open request since 2021.
- `gh event listen` waits without polling, but only for pull requests ([source][gh-event]). An Offload has none.
- After a partial re-run, the run's archive "only includes the jobs that were re-run" ([docs][partial-archive]). Logs of the other Pieces come from the earlier attempt.

## Finding the run

- GitHub looks for workflow files in the pushed commit, and "a workflow run is triggered for any workflows that have `on:` values that match". ([docs][triggers]) The push event "includes workflows that are not merged into the default branch". ([docs][push-event])
- The list of runs can be filtered by `head_sha`, `branch` and `event`, and each run has its workflow's `path`. ([REST][list-runs]) All four together pick out the generated workflow's run.
- No source says how soon after a push the run is listed.
- The commit alone is not enough: several workflows can run on it, as shown below.
- Two Offloads with the same content, parent, author and second would get the same commit SHA. Put the Offload's id in the commit message.

**One push starts no run when:**

- the commit message holds `[skip ci]` or one of its variants ([docs][skip])
- the workflow file is larger than 500 KB ([docs][limits])
- the repo's events pass a limit: 1,500 events or 500 runs in 10 seconds. Runs over the second limit are blocked, not queued ([docs][limits])
- the push was made with a workflow's own `GITHUB_TOKEN` ([docs][gh-token])

**One push starts several runs when** other workflow files in the Snapshot also match it. An invalid workflow file also gives "a failed workflow run for every new commit" ([docs][invalid]), so a run that fails with no jobs can mean bad YAML.

**A manual trigger no longer needs a search.** With `return_run_details`, the call that starts a workflow returns the run's id. ([REST][dispatch]) [ADR-0001-001](../adr/0001-001-offload-branch-carries-its-workflow.md) lists the search as one reason against it; its other reasons still stand.

**Deleting the branch** is also a push event ([webhook docs][push-hook]). For that event, the docs say the SHA "reverts to the default branch" ([docs][push-event]). So the clean-up could start workflows of the default branch.

## Rate limits

- A user has 5,000 requests an hour, shared by all their tokens and by apps that act for them. Some apps of an Enterprise Cloud organization get 15,000. ([docs][primary])
- Secondary limits: 100 requests at once, and 900 points a minute for one endpoint, where a GET costs 1 point and a POST usually 5. GitHub may change these without notice. ([docs][secondary])
- An answer of `304 Not Modified` to an authorized conditional request doesn't count against the hourly limit. ([docs][conditional])
- GitHub asks clients not to keep polling something that returns 404. ([docs][poll-404]) Wait until the job or step is `completed`, then ask for its log.

One page holds at most 100 jobs ([REST][list-jobs]), so 256 jobs take 3 requests, and the run's state takes 1 more:

| Way to follow 256 jobs | Requests |
| --- | --- |
| Run and jobs, every 15 seconds | 960 an hour |
| Run and jobs, every 5 seconds | 2,880 an hour |
| All job logs, once each | 256 |
| `gh run watch`, all 256 running | 261 for each refresh, every 3 seconds |

`gh run watch` asks for the annotations of every running job at each refresh ([source][gh-watch]), plus the run, its workflow and 3 pages of jobs. 5,000 / 261 is about 19 refreshes. `gh run view --log` gives up if more than 25 logs are missing from the archive and would have to be fetched one by one ([source][gh-25]).

## Size of the generated workflow

- **Jobs:** "A job matrix can generate a maximum of 256 jobs per workflow run." ([docs][limits]) The docs don't say whether a job outside the matrix, such as a Shared build, counts.
- **File:** 500 KB. ([docs][file-size]) With 256 Items in one matrix, that leaves nearly 2 KB for each. Writing 256 separate jobs instead would repeat services and steps, and could reach the limit.
- **Command:** a `run` block may not exceed 21,000 characters. ([docs][run-21000]) The runner's source sets the same limit for an expression ([source][expr-max]), and a text with `${{ }}` in it is turned into one expression as a whole ([source][expr-format]). Don't write all Items into one `run` block.
- **Items are text, not always plain.** A value that contains `${{` is read as an expression ([source][expr-open]) and must be escaped. Quote every Item in the YAML, or `1.10` becomes a number.
- **Job names** are cut to 100 characters ([source][name-100]). Start the name with the Item's position in the list, so that two long Items can't look the same.
- **Services and labels:** the [workflow syntax][syntax] states no limit on their number. They are written once for the whole matrix.
- **`fail-fast` is on by default,** so the first failing Piece cancels the others. ([docs][fail-fast]) The generated workflow must turn it off if every Piece should finish.

The parser in the runner's repo has its own limits, far above these. Whether GitHub's servers run the same code with the same settings is an assumption.

## What a lost job looks like

Observed on 2027-01-01 in the history of private repos that use the runners, for [issue 9](https://github.com/zeroae/gh-offload/issues/9). Nothing was started for it.

- **How often:** 7 mutation runs had 193 jobs on Spot machines. 7 of those jobs were lost, in 3 of the runs. Three integration runs with 132 Spot jobs lost none.
- **The warning:** the runners put a failed check run `ci-runner / <job name>` on the commit, two minutes before AWS takes the machine. It turns neutral if the job still passes, which happened often.
- **Usual end:** the job fails with "The self-hosted runner lost communication with the server" and lists no steps. In the 10 cases where both times were compared, that was 9 to 12 minutes after the warning.
- **Other end:** the running step fails with "Process completed with exit code 130", like a command that failed. Seen twice, with full steps, both 2 minutes after the warning.
- **Cancelled at once:** in an offload for [issue 15](https://github.com/zeroae/gh-offload/issues/15), two pieces on Fargate Spot ended 8 s after the warning. The step is `cancelled`, the annotation says "The operation was canceled.", and the job's conclusion is `failure`. Nobody had cancelled anything.
- **No end:** the runners' runbook describes a job that stayed in progress for 15 minutes after its machine was gone. A re-run was refused, a cancel did nothing, and only a force-cancel of the whole run ended it.

## What stays after a branch is gone

Observed on 2027-01-01 in private repos, for [issue 10](https://github.com/zeroae/gh-offload/issues/10). Nothing was started for it.

- **Commits:** 17 commits of old runs that no branch, tag or pull request holds any more were asked for by SHA. GitHub handed out all 17. Their runs were 7 to 48 days old; when their branches were deleted isn't known. This shows that such a fetch works, not how long it will.
- **Runs:** a trial offload whose branch had been deleted that day was still found by `branch=<name>` in the list of runs.
- **Retention:** all 23 private repos keep runs and logs for 90 days.
- **Git LFS content** doesn't go with the branch. To remove it, GitHub names two ways: "delete and recreate the repository", or contact support. ([docs][lfs-remove])

## Still unproven

For the prototype, [issue 4](https://github.com/zeroae/gh-offload/issues/4), in the canary repo:

| Question | Test that settles it |
| --- | --- |
| Can failed jobs be re-run after the branch is deleted? | Let one of two Pieces fail, delete the branch, call `rerun-failed-jobs`. Note the status code, the SHA that is checked out, and the workflow's `state`. |
| How long does the commit stay? | Repeat that re-run on one old run after 1, 7 and 29 days. One success shows only that day, never a promise. |
| Does `gh run rerun` still work then? | Run it with `--failed` on the same run. |
| Can a failed job be re-run while others still run? | Call the re-run endpoint for the failed job while the second Piece is still going. |
| Does a finished step's log work in a private repo on our runners? | While a Piece runs, ask for the log of a finished step, of the running step, and of the job. Note the codes and the delay. |
| Is a job's log ready as soon as the job says `completed`? | Ask for it at once, and note how long a 404 lasts. |
| How soon is the run listed? | Note the time from the end of `git push` to the first answer that holds the run, over about 10 pushes. |
| How many runs start from one push, and does deleting the branch start one? | List all runs for the commit after the push, and all new runs in the repo after the deletion. |
| After a partial re-run, does `filter=latest` list all Pieces or only those re-run? | List the run's jobs after the re-run above. |
| Do 256 Pieces and a Shared build fit in one run? | Push a workflow with one job and a matrix of 256. This needs 257 jobs, so leave it for the capacity ticket or make every job end at once. |

[lfs-remove]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/content/repositories/working-with-files/managing-large-files/removing-files-from-git-large-file-storage.md?plain=1#L44-L46
[rerun-intro]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/content/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs.md?plain=1#L4
[rerun-sha]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/content/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs.md?plain=1#L20
[rerun-max]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/content/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs.md?plain=1#L22-L24
[rerun-disabled]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/content/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs.md?plain=1#L26
[retention]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/data/reusables/actions/about-artifact-log-retention.md?plain=1
[get-workflow]: https://docs.github.com/en/rest/actions/workflows#get-a-workflow
[co-input]: https://github.com/actions/checkout/blob/f548e57e544e1ff5a4c46bf1e1b8685f8e4a348a/src/input-helper.ts#L81-L82
[co-refspec]: https://github.com/actions/checkout/blob/f548e57e544e1ff5a4c46bf1e1b8685f8e4a348a/src/ref-helper.ts#L96-L102
[sensitive]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/content/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository.md?plain=1#L50-L53
[recover]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/content/pull-requests/how-tos/commit-changes/troubleshooting-commits.md?plain=1#L71-L83
[gh-rerun]: https://github.com/cli/cli/blob/fea3a83c6647560cbab9245ac8c3056a7c78e646/pkg/cmd/run/rerun/rerun.go#L190-L215
[gh-getrun]: https://github.com/cli/cli/blob/fea3a83c6647560cbab9245ac8c3056a7c78e646/pkg/cmd/run/shared/shared.go#L559-L596
[rest-step-log]: https://docs.github.com/en/rest/actions/workflow-jobs#download-step-logs-for-a-workflow-run-job
[rest-job-log]: https://docs.github.com/en/rest/actions/workflow-jobs#download-job-logs-for-a-workflow-run
[rest-run-log]: https://docs.github.com/en/rest/actions/workflow-runs#download-workflow-run-logs
[d-cunla]: https://github.com/orgs/community/discussions/75518
[d-step]: https://github.com/orgs/community/discussions/75518#discussioncomment-19562148
[d-dec]: https://github.com/orgs/community/discussions/75518#discussioncomment-20599754
[step-issue]: https://github.com/github/rest-api-description/issues/7369
[gh-view]: https://github.com/cli/cli/blob/fea3a83c6647560cbab9245ac8c3056a7c78e646/pkg/cmd/run/view/view.go#L331-L338
[gh-3484]: https://github.com/cli/cli/issues/3484
[gh-event]: https://github.com/cli/cli/blob/fea3a83c6647560cbab9245ac8c3056a7c78e646/pkg/cmd/event/listen/listen.go#L119
[partial-archive]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/content/actions/how-tos/monitor-workflows/use-workflow-run-logs.md?plain=1#L71
[triggers]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/data/reusables/actions/about-triggers.md?plain=1#L15-L18
[push-event]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/content/actions/reference/workflows-and-actions/events-that-trigger-workflows.md?plain=1#L838-L848
[push-hook]: https://docs.github.com/en/webhooks/webhook-events-and-payloads#push
[list-runs]: https://docs.github.com/en/rest/actions/workflow-runs#list-workflow-runs-for-a-repository
[list-jobs]: https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run
[skip]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/content/actions/how-tos/manage-workflow-runs/skip-workflow-runs.md?plain=1#L23-L40
[limits]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/content/actions/reference/limits.md?plain=1#L31-L36
[file-size]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/content/actions/reference/limits.md?plain=1#L56-L58
[gh-token]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/data/reusables/actions/actions-do-not-trigger-workflows.md?plain=1
[invalid]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/data/reusables/actions/invalid-workflow-files.md?plain=1
[primary]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/data/reusables/rest-api/primary-rate-limit-authenticated-users.md?plain=1
[secondary]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/data/reusables/rest-api/secondary-rate-limit-rest-graphql.md?plain=1
[conditional]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/content/rest/using-the-rest-api/best-practices-for-using-the-rest-api.md?plain=1#L76-L78
[poll-404]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/content/rest/using-the-rest-api/best-practices-for-using-the-rest-api.md?plain=1#L135
[gh-watch]: https://github.com/cli/cli/blob/fea3a83c6647560cbab9245ac8c3056a7c78e646/pkg/cmd/run/watch/watch.go#L235-L276
[gh-25]: https://github.com/cli/cli/blob/fea3a83c6647560cbab9245ac8c3056a7c78e646/pkg/cmd/run/view/logs.go#L75-L81
[run-21000]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/content/actions/reference/workflows-and-actions/workflow-syntax.md?plain=1#L867
[syntax]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/content/actions/reference/workflows-and-actions/workflow-syntax.md?plain=1#L1423
[fail-fast]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/data/reusables/actions/jobs/section-using-a-build-matrix-for-your-jobs-failfast.md?plain=1#L3
[expr-max]: https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Sdk/Expressions/ExpressionConstants.cs#L32
[expr-format]: https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Sdk/WorkflowParser/ObjectTemplating/TemplateReader.cs#L593-L621
[expr-open]: https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Sdk/WorkflowParser/ObjectTemplating/TemplateReader.cs#L495-L503
[name-100]: https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Sdk/WorkflowParser/Conversion/JobNameBuilder.cs#L51-L55
[live-feed]: https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Common/ResultsServer.cs#L24
[dispatch]: https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event
