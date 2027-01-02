# A preset is a cut-down GitHub job, and any other key is refused

Status: Proposed

A preset in `.github/offload.yml` uses `runs-on`, `env`, `services`, `timeout-minutes`, `run` and `working-directory` with GitHub's spelling and meaning, so a block can be copied from the repo's CI. Only what GitHub has no fitting short form for has words of our own: `presets`, `setup`, `items`, `build`, `path` and `max-pieces`, which is not GitHub's `max-parallel` ([ADR-0001-007](0001-007-all-pieces-start-unless-a-limit-is-asked.md)). Any other key stops the command before the push, with its line and what to use instead. A wrong runner label would otherwise wait for a runner that never comes, and a key that is left out without a word would run something else than the file says.

Every piece of a preset gets the same machine and services. The command needs to know both to add the right labels, and expressions that choose them for each item can only be worked out on GitHub.

## Considered Options

- **A full GitHub job, with `steps` and `strategy.matrix`.** Rejected: the command can't tell which step is the one whose output and exit code it returns.
- **Short words of our own, such as `cpu: 2`.** Rejected: a second vocabulary, and nothing can be copied from CI.
- **Items that override the machine or the services.** Rejected for now: a suite whose groups need different machines becomes two presets, and a group that doesn't need a service starts it anyway.
- **Ignore unknown keys, or pass them to GitHub.** Rejected: the first changes the run unnoticed, the second can clash with what the command generates.

## Consequences

- An older version of the command refuses a file that uses a newer key. The message names the upgrade when a newer release exists, and otherwise only calls the key unknown ([ADR-0001-011](0001-011-old-major-version-refuses-to-start.md)).
- `gh offload <name>` runs a preset, so a preset can't have the name of a subcommand. Each new subcommand may take a name that a repo already uses.
- Two presets for one suite each run the shared build.
- `env` is set for the whole job, as on GitHub, so the setup steps see it too.
