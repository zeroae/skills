# Only Ctrl-C cancels an offload; any other stop leaves it running

Status: Proposed

Ctrl-C cancels the offload, as it would stop a local command. When the command ends in another way, such as a closed terminal or an agent's time limit, the offload goes on, and `gh offload watch <id>` comes back to it. Agents' time limits are often shorter than these runs, and a cancel can't be undone.

At a terminal the command reads Ctrl-C as a key, with the terminal in raw mode. A signal would end `gh` at once: the prompt comes back while the cancel is still under way, and the command's exit code is lost. Tried with `gh` 2.104.0 on Linux.

## Considered Options

- **Every stop cancels,** as for a local command. Rejected: an agent's time limit of 10 minutes would throw away a run of 90.
- **Ctrl-C asks first.** Rejected: one more step for the most common wish. The key `d` leaves the offload running.
- **Ctrl-C leaves it running.** Rejected: people expect it to stop the work, and the runners would go on for nothing.

## Consequences

- A forgotten offload uses the runners until it ends, at most until their limit of 2 hours. The first lines therefore always name the id and the command to come back.
- Nothing may rely on the workstation being there at the end, such as the deletion of the offload branch.
- Without a terminal, Ctrl-C arrives as a signal. The command still sends the cancel, but `gh` is gone before it is confirmed. When only `gh` is killed, the command isn't told at all.
- The command must restore the terminal's mode on every way out.
