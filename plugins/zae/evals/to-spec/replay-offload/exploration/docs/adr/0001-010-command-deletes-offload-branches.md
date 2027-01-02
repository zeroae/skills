# The command deletes offload branches, at its next use if need be

Status: Proposed

An offload branch goes at once when every piece has passed, and 7 days after the last run ended in every other case. `gh offload` deletes it: whoever follows the offload does it when it is due, and otherwise the next `gh offload` command in that repo clears everything overdue, whoever started it. The workstation is often gone at the end (ADR-0001-004), and jobs get no write access to the repo, so neither can be relied on.

## Considered Options

- **The offload's own jobs delete the branch.** Rejected: they would need write access, which the owner already decided against for retries (ADR-0001-008).
- **A scheduled workflow in each repo.** Rejected: each repo would have to merge a workflow with write access before its first offload.
- **Only an explicit clean-up command.** Rejected: branches pile up until someone remembers.
- **Delete every branch at once.** Rejected: each retry would rest on GitHub still having a commit that no branch holds. It did in every case tried, up to 48 days after the run, but GitHub promises nothing.
- **Clean up only one's own branches.** Rejected: those of someone who stops using the command, or of a bot account, would stay for good.

## Consequences

- In a repo where nobody uses the command again, the last branches stay. That is accepted.
- The clean-up asks nothing, and when it fails, the command's own result and exit code stay the same.
- It only touches a branch `offload/<id>` whose newest commit this command made, and never one with a run that goes or waits. Each new try starts the 7 days again. A branch that never got a run counts from its push.
- The deletion must name the commit that was checked (`git push --force-with-lease=<ref>:<commit>`), so that it can't remove a retry that was pushed in between.
- `watch` and `list` must not need the branch: they find an offload's runs by the branch's name, which GitHub still lists after the deletion, until the repo's retention period ends.
- `retry` after the deletion is an attempt: it finds the commit through the old run and pushes the branch again. If GitHub no longer has the commit, it says so and returns 125.
- The same clean-up removes logs on the workstation that are older than 30 days.
