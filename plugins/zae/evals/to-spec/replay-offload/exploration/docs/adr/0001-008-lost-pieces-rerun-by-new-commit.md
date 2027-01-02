# A piece runs again through a new commit on the offload branch

Status: Proposed

AWS can take back a Spot machine at any time, and a lost piece says nothing about the code. So the command runs each lost piece again by itself, up to two more times, for as long as it follows the offload. `gh offload retry <id>` uses the same way for the pieces a person chooses. A failed piece is never run again by itself.

To run pieces again, the command pushes a new commit to the same offload branch: the same snapshot, with a workflow that lists only those pieces. An offload can therefore have several GitHub runs, and a piece's newest try is its result. The new try starts while the other pieces still run.

## Considered Options

- **GitHub's own "re-run failed jobs".** Rejected: GitHub refuses it until every job of the run has ended, so a piece lost in minute 5 of a 90-minute offload would start again after minute 90. It then restarts either one job or all failed ones, real failures included. It would have kept the files of the shared build.
- **Both, chosen by whether there is a shared build.** Rejected: two mechanisms with different timing, to keep in step.
- **The offload restarts its own pieces from the cloud.** Rejected by the owner: its jobs would need the right to write to the repo, and a token that can push workflow files.
- **Only report the loss.** Rejected: 3 of 7 recent mutation runs of a private repo lost at least one job.

## Consequences

- The shared build runs again for each new commit, because the artifact store hands out files only inside one run. In a mutation run that was 23 minutes and $0.15 for two lost pieces.
- Tried once: the new run started while five pieces of the first one still ran, and both ended normally.
- With nobody following, nothing is run again. `watch` on an offload that still runs takes this over. On one that has ended, it starts nothing and names the `retry` command.
- Two followers can't start the same piece twice: both push on top of the same commit, and GitHub refuses the second push. The push must therefore never be forced.
- `list`, `watch` and `cancel` have to gather all runs of an offload branch.
- Each push also starts any other workflow of the repo that matches it, as ADR-0001-001 says of the first one.
- The groups that hold a limit on pieces (ADR-0001-007) need the same names in every run of an offload, or the limit doesn't hold across tries.
- A retry needs the snapshot, so it is certain only for as long as the offload branch exists. After that, it works if GitHub still has the commit (ADR-0001-010).
