# A command that is a major version behind refuses to start an offload

Status: Proposed

Before each offload and each retry, the command asks GitHub for its newest release. When that release has a higher major number, the command pushes nothing, returns 125 and prints the upgrade command. So a release that older versions can't do without gets a new major number, and that alone stops them.

The command rests on names that the runners own: their labels and the name of their check run. When one changes, an old version fails without a word. Its jobs wait up to 24 hours for a runner that never comes, or it reports a lost piece as a failed one. `gh` doesn't tell users in time: its own notice of a new release shows only at a terminal, and only after a command that succeeded, so agents never see it.

## Considered Options

- **Warn, but go on.** Rejected: an agent can still take a wrong result for a real one.
- **Read the names from a file that the runners publish.** Rejected: it covers a rename but not a new rule, and the two repos would have to agree on a format.
- **The command upgrades itself.** Rejected: the version changes between two runs unnoticed, and on Linux the file can't be replaced while another offload runs from it.
- **A file that names the oldest version allowed.** Not needed: the major number says the same, and the release is asked for anyway.

## Consequences

- The first release is 1.0.0, since 0.x has no major number to go by.
- A version is major when an older one would wait for nothing or misread a result, when a name that the agents' skill uses changes (`--allow`, `watch`, `retry`, `cancel`, the exit code 125), or when a preset key goes away or changes its meaning. A new key or flag is a minor version.
- The check runs beside the snapshot, and the push waits at most 2 seconds more for it. Without an answer the command goes on, so this is a guard against accidents and not a guarantee.
- Within one major number, every version handles every offload, so the format of what an offload leaves on its branch and in its run can change only with a new major number. Each offload records the version that made it.
- Across major numbers, `list`, `watch` and `cancel` work, with a warning that a result may be misread. `retry` and the automatic new try of a lost piece are refused, in both directions. The advice is to start a new offload.
- When the runners change a name, the order matters: first a release that knows both the old and the new name, then at least a day, since offloads that already run keep their version, then the runners.
