# AWS's warning, not the exit code, tells a lost piece from a failed one

Status: Proposed

A piece is lost if it didn't pass and AWS's warning for its machine came before it ended, whatever its exit code. It is also lost if GitHub lost contact with the machine, or if no machine could be had for a piece with services. The warning is the check run `ci-runner / <job name>` that the runners put on the commit, two minutes before AWS takes the machine. A piece that passes in those two minutes has passed.

The exit code alone misleads. Some reclaimed jobs end with "exit code 130", as if the command had failed, and a database beside the command may be stopped first, so that the command fails with an ordinary code such as 1.

GitHub can also show a lost piece as cancelled, with "The operation was canceled.", seconds after the warning. So that annotation alone doesn't mean that somebody cancelled it.

## Considered Options

- **Lost only if there is no exit code, or 130 after a warning.** Rejected: a test that fails because its database was being stopped would be reported as a real failure.
- **GitHub's result alone.** Rejected: GitHub marked most reclaimed jobs as failed only 9 to 12 minutes after the warning, and one not at all.

## Consequences

- A real failure in the last two minutes of a machine is run once more, and then fails again.
- The warning alone starts nothing. The next try starts when the piece has ended without passing, or 3 minutes after the warning.
- A job can stay "in progress" after its machine is gone. It doesn't hold up the offload's result. The command force-cancels that GitHub run once nothing else in it is running, since a force-cancel ends the healthy jobs too.
- The command depends on the name and the titles of the runners' check run. The check run carries the job's name and no id, so each piece's job name must be unique in its run. A new try is on a new commit, so an old warning can't be taken for a new one.
