# AGENTS.md

## Live evals

Live evals are the eval cases under `plugins/zae/evals/` (run with `claude plugin eval` or by hand with `claude -p`) and the host evals `plugins/zae/evals/codex.py` and `plugins/zae/evals/antigravity.py`. Each runs real sessions on the owner's accounts.

Before a batch of runs, lift AppArmor's limit on unprivileged user namespaces, which keeps the `bwrap` sandbox of `claude plugin eval` from starting on Ubuntu 24.04. Set it back after the last run:

```bash
sudo sysctl -w kernel.apparmor_restrict_unprivileged_userns=0   # before the runs
sudo sysctl -w kernel.apparmor_restrict_unprivileged_userns=1   # after the last run
```

That alone was not enough on 2026-12-12: AppArmor's `unpriv_bwrap` profile still applies to `/usr/bin/bwrap`, and `claude plugin eval` ran only with a copy of `bwrap` outside `/usr/bin`, after which its commands still exited 1 on a read-only cwd file. Until that is solved, run the `claude plugin eval` cases by hand with `claude -p`.

`sudo` needs the owner's password: ask for it once, when the batch starts. If the owner declines, run what does not need it (`claude -p` by hand, `antigravity.py`) and say which runs were skipped.

`codex.py` does not depend on that limit: Codex's own sandbox (`codex sandbox -- <command>`) runs with it on. Yet inside `codex exec --sandbox read-only`, Codex sometimes answers "Command denied by sandbox", even for `pwd`, and the same case passes on another run (seen with Codex 0.179, cause unknown). Run `codex.py` against `main` too, so a denied case is not read as a failure of the change.
