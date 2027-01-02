# All pieces start at once, unless a limit is asked for

Status: Proposed

An offload gives all its pieces to the runners at once, and nothing holds back several offloads at the same time. The runners start jobs in the order they came, within one vCPU budget for each kind of machine, so a long list can keep later pull requests waiting. The owner accepted that on 2027-01-01: results come as soon as the runners allow, and a run in no hurry can ask for less, with `--max-pieces <n>` or `max-pieces` in its preset.

The limit is built from GitHub's concurrency groups, not from `strategy.max-parallel`. Each offload has as many groups of its own as pieces may run, and each piece belongs to one of them, with `queue: max` so that waiting pieces aren't cancelled. In the trial, GitHub showed the pieces held by `max-parallel` as `queued`, and the runners started a machine for each, which then waited and held its vCPUs. Pieces held by a group were `pending`, and got a machine only when their turn came.

## Considered Options

- **A limit of 32 vCPUs for each offload by default.** It was recommended, as about a quarter of a budget. The owner wanted the speed.
- **One limit for all offloads of a repo.** Rejected: a test run of 5 minutes could wait hours behind a mutation run, and offloads of other repos would still add up.
- **A budget for offloads in the runners' stack.** Not now. It is the only limit that holds across repos.
- **`strategy.max-parallel`.** Rejected after the trial, see above.

## Consequences

- With a limit, the next piece of a group started 85 to 96 s after the one before it ended, so a limit suits long pieces.
- Each piece is given its group before the run starts. A group with slow pieces goes on while another is already done.
- By GitHub's documentation, at most 100 jobs can wait in a group, and more are cancelled. So the command must refuse a limit that puts more than 101 pieces in one group: with 256 pieces, a limit of 1 or 2.
- A waiting piece of a limited offload joins the runners' line only when its turn comes, so pull requests that already wait go first.
