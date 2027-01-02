# Can output be shown while a command still runs?

Research for [issue 12](https://github.com/zeroae/gh-offload/issues/12), read and observed on 2027-01-01. Source links are pinned to the commit that was read. "Run", "job" and "step" are GitHub's words: an **Offload** is one run, and a **Piece** is one job of it.

Each claim is **stated** by a source, **observed** with read-only requests to running jobs of public repos, or **inferred**. No run was started for the research itself. A trial later the same day tried output windows; its results are under [What the trial showed](#what-the-trial-showed), and where they differ from the text above, they are right.

## Answers

1. **Yes, through the ordinary API, if the workflow is built for it.** Run the command as a [background step](#route-2-output-windows) and let short steps after it each show the next 10 to 60 seconds of its output. A finished step's log can be read at once. This needs no new access, no secret and no change to the ci-runner stack.
2. **A running step's log isn't always a 404.** It can be read as soon as the step has printed 2 MB, and then grows by 2 MB at a time. The trial's command probably printed less (inferred). For most commands this is too coarse to be a route.
3. **GitHub's own page reads a live feed that a `gh` token can't reach.** The pages treat the token as nobody.
4. **The limit is requests, not delay.** With windows of one minute, a followed Piece costs 60 requests an hour. That suits about 25 Pieces at once. For more, show one line for each Piece, which costs nothing extra.
5. **Every other route is worse or needs the owner:** write permissions for the job, an AWS change, or a third party that sees the output.

| Route | `gh` token with `repo` | How late | 256 Pieces | New access or stack change |
| --- | --- | --- | --- | --- |
| 1. GitHub's live feed | no | under 1 s | no | not possible |
| 1b. The running step's log | yes | until the next 2 MB | yes | none |
| 2. Output windows | yes | window + 1 to 6 s + polling | follow about 25 | none |
| 2b. Last line as a step name | yes | the same | yes, no extra requests | none |
| 3a. Artifacts during the run | yes | interval + upload | no, 2 requests a look | none, but uses artifact storage |
| 3b. Check run, status, comment | yes | seconds | no, 1,000 writes an hour for the repo | write permission |
| 3c. A git ref | yes | seconds | no, 6 pushes a minute | `contents: write` |
| 4a. AWS logs or artifact store | no, AWS sign-in | seconds | yes | stack change |
| 4b. Tunnel or relay | no | under 1 s | 256 connections | owner, and a third party |

## Route 1: what GitHub's page shows

**The sending side** (stated, runner source). The runner puts each line in a queue and sends it over a websocket, every 250 ms in the first minute and every 500 ms after that ([source][queue-delay]). The address, `FeedStreamUrl`, comes with the job, and the runner uses the job's own token ([source][feed-url]). The feed is best effort: lines are dropped when 1,024 are waiting, and cut after 1,024 characters ([source][queue-drop]).

**The reading side.** No GitHub document describes it, and the REST reference has no endpoint for it.

- Observed: the page of a running job in `rust-lang/rust` answers the same with the `gh` token as with no token: "Sign in to view logs", with no user name in it. The page's own log address, `/commit/<sha>/checks/<id>/logs/<step>`, answers 404 to both, also for a finished step.
- Stated: a user must be logged in to see a run's page, also in a public repo ([docs][page-login]).
- User reports: the page's feed needs the browser's session cookie ([discussion][d-44250]). One tool runs a headless browser to get at it ([octotail][octotail]).

So this route needs the user's browser session. That is a much stronger secret than the `gh` token, and GitHub can change the page at any time. Don't build on it.

### Route 1b: the running step's log, in blocks of 2 MB

Stated: the runner also writes each step's log to a file, and uploads it when it reaches 2 MB, while the step still runs ([source][block-size]). It appends each block to one file in GitHub's storage ([source][append]).

Observed, with `GET /repos/{o}/{r}/actions/jobs/{id}/steps/{n}/logs` on steps that were `in_progress`:

| Running step | First look | Later |
| --- | --- | --- |
| `nodejs/node`, build, 24 minutes in | 7 blocks, 14.7 MB | 8 blocks, 16.8 MB |
| `rust-lang/rust`, build A, 44 minutes in | 404 | 71 s later: 1 block, 2.1 MB, written 19 s before |
| `rust-lang/rust`, build B | 404 | 1 block, written 14 s before |
| `nodejs/node`, tests, 17 minutes in | 404 | 4 minutes later: 404 |

- The job's log behaves the same: readable while the job runs, once it holds 2 MB.
- The API redirects to a storage link. The link I read was stamped valid for 10 minutes, although the docs say 1, and it answered range requests. So one API request can serve many reads.
- This corrects the table in [the earlier note](github-actions-runs.md#logs). It would also explain the 404s reported there, if those steps had printed less than 2 MB (inferred).

**Filler** (inferred): a step could print 2 MB of filler whenever its lines should appear. Ten looks would put 20 MB in the step's log and 20 MB in the job's. It buries the real output and leans on a number that GitHub never promised. Not recommended.

## Route 2: output windows

GitHub has background steps: `background: true` lets the job go on to the next step, and a `wait` step collects the result ([docs][bg-docs]). The runner has them since 2.335.0, of June 2026 ([release][bg-release]). The stack builds its image on GitHub's `latest` ([source][ci-image]), and its patched runner for services on Fargate on GitHub's newest release ([source][ci-patched]).

```yaml
steps:
  - id: command
    background: true
    run: |                              # keeps the exit code; the log also goes to a file
      set -o pipefail
      { the command; } 2>&1 | tee "$RUNNER_TEMP/offload.log"
  - name: Output 1
    run: show-window 10                 # new whole lines for 10 s, or until the command ends
  - name: Output 2
    if: env.OFFLOAD_DONE != '1'         # set through GITHUB_ENV by the window that saw the end
    run: show-window 10
  # … up to the job's timeout
  - wait: command
```

**What holds it up:**

- **Logs of finished steps next to a running one.** Observed in a job of `stablyai/orca`: background step 6 was running and answered 404, while steps 7, 9 and 11, which started at the same time or later, were finished and gave their logs.
- **Delay.** Observed once: a log was readable 2 s after its step ended. The trial saw 4 to 6 s at its first look. With windows of 30 s and polling timed to their end, a line should be 2 to 40 s late (inferred).
- **Exit code.** A background `run` step goes through the same code, which writes `Process completed with exit code 7.` as an error of the step ([source][exit-msg]), so the annotation should be there as before (inferred). The job fails at the `wait` step ([docs][bg-docs]).
- **Cancelling** the run also stops the background step ([source][bg-cancel]).
- **Number of steps:** "you can run an unlimited number of steps", but GitHub "only displays the first 1,000 checks" ([docs][steps-max]). At most 10 background steps run at once ([docs][bg-docs]); this needs one.
- **Size:** 220 windows took 27 KB when generated as JSON, out of 500 KB. The steps are written once for the whole matrix.
- **Leftover windows** are skipped by their `if`, which the runner evaluates itself without starting a process ([source][step-skip]).
- **Secrets:** each window's lines pass the runner's masking again ([source][mask]). The file itself isn't masked, and is gone with the machine.
- **`services`** aren't affected (inferred): they belong to the job, not to a step.

**Window lengths.** Six of 10 s, eighteen of 30 s, then one a minute: 124 windows cover 110 minutes. A window should stay open while nothing is printed, up to a few minutes, so that quiet commands use fewer.

**Requests.** Polling the run and its jobs takes 960 an hour, and each followed Piece 60 more:

| Pieces followed at once | Requests an hour, windows of 1 minute |
| --- | --- |
| 10 | 1,560 |
| 25 | 2,460 |
| 64 | 4,800, too close to the 5,000 that all the user's tools share |
| 256 | 16,320, impossible |

- The stack runs at most 128 Spot vCPUs ([README][ci-caps]), so 64 Pieces of the smallest size on one capacity. 256 never run at once.
- The choice is the reader's: the windows are there for every Piece, and each log stays readable. The command can follow a few Pieces live and read the others when they end.
- Each step adds about 185 bytes to the list of jobs (observed), also before it starts. With 124 windows, 256 Pieces make about 6 MB for each poll, before compression. Poll less often then.

**What the page looks like** (inferred): the command's step streams as today, followed by a long list of "Output" steps, many of them skipped. The job's full log holds each line twice. Who can see the output doesn't change.

**What breaks it:** a command that buffers its output when it isn't on a terminal, which is as late here as in any log; a progress bar without line ends; and a change to background steps. If a window fails to appear, the log of the command's step is still there at the end, so the fallback is today's behaviour.

**Without the new keyword** (`command &` in step 1): this also works by the source. The runner kills leftover processes only in "Complete job", by the variable `RUNNER_TRACKING_ID` ([source][orphan]). But then the last step must bring back the exit code, and cancelling needs care. The keyword is better.

### Route 2b: the last line as a step name

A step's `name` may use `env` and `steps` ([docs][contexts]). The runner works it out just before the step starts, masks it, and sends it to GitHub ([source][name-eval], [when][name-time]). So each window can save its last line, and the next window can carry it as its name. The list of jobs then holds one fresh line for every Piece, such as `142 of 900 tests`, in the 3 requests that are made anyway.

Observed: names built from earlier steps' outputs appear in the API, in `acheronfail/chords` and `toeverything/AFFiNE`, after the run. That they appear while the job runs is inferred. GitHub states no maximum length.

## Route 3: written where the API can read it

The generated workflow can give its job's `GITHUB_TOKEN` more rights with a `permissions:` key, and every right it doesn't name becomes `none` ([docs][perms]). The organization can forbid write access. By this map's rules, new access for jobs is the owner's decision, even where GitHub allows it: the command under test could use the same token.

| Place | Permission | Why not |
| --- | --- | --- |
| Artifact | none: uses the runner's own token, which only actions get, not `run` steps ([source][runtime-token]) | Readable during the run ([toolkit][art-live]), but never changed after upload, so each look is a new zip: 500 for a job ([README][art-500]), 2 requests each, not masked. The stack's README already reports "Artifact storage quota has been hit" ([README][ci-quota]) |
| Check run's text | `checks: write` | 65,535 characters ([REST][check-run]). `GITHUB_TOKEN` has 1,000 requests an hour for the whole repo ([docs][token-rate]): with 256 Pieces, one update each in 15 minutes |
| Commit status | `statuses: write` | One short line, 1,000 for a commit and context; the same 1,000 requests |
| Comment or gist | `issues: write`, or a user's token for a gist | 80 new items a minute and 500 an hour ([docs][secondary]). A comment notifies people; a gist needs a new secret |
| Git ref or commit | `contents: write` | One `git fetch` could read all Pieces without using the hourly limit, but the recommended maximum is 6 pushes a minute for a repo ([docs][push-rate]). The job could also push to other branches |
| Annotations, job outputs | none | The runner sends them when the job ends ([source][annot]) |
| Job summary, cache | none | A summary is uploaded when its step ends ([docs][summary]). The REST API can read neither |

Apart from artifacts and git, no row can beat the windows, because a finished step's log is itself a place the API can read.

## Route 4: our own route from the runner to the workstation

- **Network** (stated, ci-runner): nothing can connect to a runner, and everything outbound is open ([template][ci-net]). Runners hold no AWS credentials ([template][ci-norole]). So the job would have to dial out.
- **Artifact store:** the bucket refuses every read and write from outside the stack's network ([template][ci-bucket]), so a workstation can't read it. It would take a change to the bucket's policy or a new broker function, `id-token: write` for the job, and AWS access for the user.
- **Logs in AWS:** a Fargate task already sends the runner's own output to a log group ([template][ci-logs]), without the steps' lines. The runner's switch `ACTIONS_RUNNER_PRINT_LOG_TO_STDOUT` adds its own trace ([source][stdout]), not a clean copy of the output. An EC2 runner sends nothing there. It would take a stack change, and every reader would need an AWS sign-in.
- **Tunnel or relay:** the job would download a client and connect to a service of a third party, or to one we run. Most need an account, so a secret in the job. Without one, whoever learns the address reads the output. A public key in the Snapshot could encrypt it from end to end (inferred), but private output would still leave through a service that the owner hasn't approved.
- **GitHub's debugger:** re-running one job with `enable_debugger` opens a tunnel from the runner ([REST][rerun-job], [source][dap]). It needs a second run, holds the job until a client connects, and sends its own console, not the steps' lines ([source][dap-out]). Not a route.

## Recommendation

**Use output windows (route 2), with the last line as the step's name (2b).** It is the best route that needs nothing from the owner.

**Put it in the first version.** The trial passed, and the owner agreed on 2027-01-01. A Piece of 90 minutes that shows nothing is the largest gap to "as if it had run locally". The cost is one small script and a list of steps in a workflow that is generated anyway.

- Follow all Pieces live while at most 10 run, which leaves over 3,000 requests an hour to the user's other tools. Above that, show one line for each, and follow the one the user picks.
- Take the exit code from the annotation, and the complete log from the command's step.
- Don't ask for a running step's log: it is a 404 for most commands, and GitHub asks clients not to repeat those.

## What the trial showed

[Issue 13](https://github.com/zeroae/gh-offload/issues/13) ran one Offload of three Pieces on `ci-fargate-spot`, `ci-cpu-2`, one with a service, in a private repo on 2027-01-01. The code is on [`prototype/13-output-windows`](https://github.com/zeroae/gh-offload/tree/prototype/13-output-windows/prototype). Each Piece had 124 windows: six of 10 s, eighteen of 30 s, the rest of 60 s. All of this is **observed**, once.

| Question | Result |
| --- | --- |
| Do background steps work on our runners, also on the patched one with a service? | Yes, with runner 2.339.1. |
| Does the annotation still hold the exit code, once? | Yes: `Process completed with exit code 7.`, one time. |
| How late are the lines? | Median 13 to 14 s, at most 36 s, polling about every 4 s. A window's log was read 2 to 7 s after its end, always at the first request. |
| Are lines lost or doubled? | No: 50,580 numbered lines, each once and in order, 50,000 of them printed at once (5 MB). A last line without a line end arrived too. |
| How long do leftover windows take? | 113 were skipped in less than 0.1 s. |
| Does a step's new name show while the job runs, and how long may it be? | Yes. Names of 50, 300 and 2,000 characters arrived whole. |
| Does cancelling stop the command, and what can be read? | The command printed for about 17 s after the request, and was killed when the job completed. All windows, also the one that was cut off, and the command's own log could be read. A step with `if: always()` after the `wait` showed the lines that came after the command's step was cut. |
| Does the 2 MB block also hold in a private repo? | Yes: 404 until the step had printed 5 MB, then 200 with the three full blocks, while the step still ran. |
| How big is the list of jobs? | 74 KB for 3 Pieces, 2.7 KB compressed, 0.4 s in the median. So about 6 MB for 256 (inferred). |

**What the trial added:**

- **A window repeats workflow commands.** A `::warning::` that the command prints would count again when a window shows it. Each window wraps its lines in `::stop-commands::`, and the one warning of the trial stayed one. The two marker lines are for the client to drop.
- **Masks work across steps:** a value masked by the command was `***` in the windows too.
- **GitHub puts a byte-order mark at the start of every 2 MB block** of a log, in the middle of the file. The client has to remove each one.
- **A window prints as it reads,** not at its end, so a cancelled window keeps its lines.
- **Skipped windows take the last line as their name,** since GitHub works the name out for them as well.
- **Following 3 Pieces took 163 requests in 6 minutes.**

Not tried: 256 Pieces, windows of 60 s, EC2, and a command that runs longer than 12 minutes.

[queue-delay]: https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Common/JobServerQueue.cs#L31-L36
[feed-url]: https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Common/JobServerQueue.cs#L124-L138
[queue-drop]: https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Common/JobServerQueue.cs#L237-L253
[page-login]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/content/actions/how-tos/monitor-workflows/use-workflow-run-logs.md?plain=1#L22
[d-44250]: https://github.com/orgs/community/discussions/44250#discussioncomment-13262995
[octotail]: https://github.com/getbettr/octotail/blob/32463004156bc8d30efb4f904bd15f9a500fa695/README.md
[block-size]: https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Common/Logging.cs#L102-L165
[append]: https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Sdk/WebApi/WebApi/ResultsHttpClient.cs#L354-L364
[bg-docs]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/content/actions/reference/workflows-and-actions/workflow-syntax.md?plain=1#L1094-L1130
[bg-release]: https://github.com/actions/runner/releases/tag/v2.335.0
[ci-image]: https://github.com/zeroae/ci-runner/blob/70c82339bd291fa8002629e02f4c2db95e23c688/image/Dockerfile#L3
[ci-patched]: https://github.com/zeroae/ci-runner/blob/70c82339bd291fa8002629e02f4c2db95e23c688/patched-runner/build.sh#L17-L18
[exit-msg]: https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Worker/Handlers/ScriptHandler.cs#L354
[bg-cancel]: https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Worker/BackgroundStepCoordinator.cs#L228-L232
[steps-max]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/content/actions/reference/workflows-and-actions/workflow-syntax.md?plain=1#L603
[step-skip]: https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Worker/StepsRunner.cs#L231-L236
[mask]: https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Worker/ExecutionContext.cs#L1101-L1124
[ci-caps]: https://github.com/zeroae/ci-runner/blob/70c82339bd291fa8002629e02f4c2db95e23c688/README.md?plain=1#L42-L44
[orphan]: https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Worker/JobExtension.cs#L891-L937
[contexts]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/content/actions/reference/workflows-and-actions/contexts.md?plain=1#L111
[name-eval]: https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Worker/ActionRunner.cs#L329-L352
[name-time]: https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Worker/StepsRunner.cs#L211-L215
[perms]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/data/reusables/actions/github-token-available-permissions.md?plain=1#L25
[runtime-token]: https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Worker/Handlers/NodeScriptActionHandler.cs#L57
[art-live]: https://github.com/actions/toolkit/blob/01538f29fbbf970ef8b044790b8c4f5139406db2/packages/artifact/README.md?plain=1#L29-L31
[art-500]: https://github.com/actions/upload-artifact/blob/cf430e030ddbb5b0abf93d22962f4752f3646cd9/README.md?plain=1#L458
[ci-quota]: https://github.com/zeroae/ci-runner/blob/70c82339bd291fa8002629e02f4c2db95e23c688/README.md?plain=1#L328
[check-run]: https://docs.github.com/en/rest/checks/runs#update-a-check-run
[token-rate]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/data/reusables/rest-api/primary-rate-limit-github-token-in-actions.md?plain=1
[secondary]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/data/reusables/rest-api/secondary-rate-limit-rest-graphql.md?plain=1#L9
[push-rate]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/content/repositories/creating-and-managing-repositories/repository-limits.md?plain=1#L54
[annot]: https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Worker/JobRunner.cs#L332
[summary]: https://github.com/github/docs/blob/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/content/actions/reference/workflows-and-actions/workflow-commands.md?plain=1#L931
[ci-net]: https://github.com/zeroae/ci-runner/blob/70c82339bd291fa8002629e02f4c2db95e23c688/template.yaml#L802-L811
[ci-norole]: https://github.com/zeroae/ci-runner/blob/70c82339bd291fa8002629e02f4c2db95e23c688/template.yaml#L812-L815
[ci-bucket]: https://github.com/zeroae/ci-runner/blob/70c82339bd291fa8002629e02f4c2db95e23c688/template.yaml#L1160-L1173
[ci-logs]: https://github.com/zeroae/ci-runner/blob/70c82339bd291fa8002629e02f4c2db95e23c688/template.yaml#L889-L895
[stdout]: https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Common/HostContext.cs#L115-L120
[rerun-job]: https://docs.github.com/en/rest/actions/workflow-runs#re-run-a-job-from-a-workflow-run
[dap]: https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Worker/JobExtension.cs#L653-L669
[dap-out]: https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Worker/Dap/DapDebugger.cs#L1175-L1213
