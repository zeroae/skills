# The exit code 125 means that the offload has no result

Status: Proposed

Scripts and agents must tell "the tests failed" from "the offload didn't work", because the first asks for a fix and the second for another try. So the command returns:

| Code | Meaning |
| --- | --- |
| 0 | every piece passed |
| the command's own code | a piece failed; with several, the first failed one in list order |
| the shared build's own code | the shared build failed, so no piece ran |
| 124 | a piece reached its time limit; it counts as failed |
| 125 | no result: refused, never started, a piece was lost for good or its command never began, or the user left while it ran |
| 130 | cancelled |

A failed piece counts more than a lost one: something is known to be wrong. A failed shared build returns its own code, as in a local `build && test`, because a compile error asks for a fix. 124 is what the `timeout` command returns. `docker run` uses 125 for its own errors too, and `git bisect run` skips a commit on 125. `gh` passes an extension's exit code on unchanged.

## Considered Options

- **1 for every problem.** Rejected: it is also the code of most failing test runs.
- **0 when the user leaves.** Rejected: `gh offload … && deploy` would go on without a result. Only `--detach`, which asks for no result, returns 0.
- **The highest code of all failed pieces.** Rejected: it says no more than the first one, and is harder to explain.

## Consequences

- A command that itself exits with 124, 125 or 130 looks the same. The last line on stderr says which it was.
