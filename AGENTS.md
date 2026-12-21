# AGENTS.md

## Live evals

Live evals are the eval cases under `plugins/zae/evals/` (run with `claude plugin eval`) and the host evals `plugins/zae/evals/codex.py` and `plugins/zae/evals/antigravity.py`. Each runs real sessions on the owner's accounts.

Run `claude plugin eval` in a clean environment. Started from inside a Claude Code session, it inherits that session's `CLAUDE_CODE_*` variables, and every Bash command in the eval then exits 1 on a read-only `cwd-*` file:

```bash
env -i HOME="$HOME" USER="$USER" LANG=C.UTF-8 PATH="$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin" \
  CLAUDE_CONFIG_DIR="$CLAUDE_CONFIG_DIR" \
  claude plugin eval plugins/zae --case <case> --runs 1 --scaffold --allow-tools Bash \
  --trust-plugin --no-publish --json <out>/r.json --output-dir <out>
```

Do not set `TMPDIR` for it: a long temp path breaks the sandbox's socat bridge sockets.

A case that grants Bash runs in Claude Code's OS sandbox, and there is no flag to turn it off. The machine needs:

- `socat` and `bwrap`.
- On Ubuntu 24.04, an AppArmor profile that lets `/usr/bin/bwrap` create user namespaces (`profile bwrap /usr/bin/bwrap flags=(unconfined) { userns, }` in `/etc/apparmor.d/bwrap`), with Ubuntu's `bwrap-userns-restrict` profile disabled. Without them, Bash fails with `apply-seccomp: write /proc/self/setgroups ... Permission denied`.
- No `credential_process` in `~/.aws/credentials` or `~/.aws/config`. The eval refuses to grant Bash while one is there.

`codex.py` runs under Codex's own sandbox. Inside `codex exec --sandbox read-only`, Codex sometimes answers "Command denied by sandbox", even for `pwd`, and the same case passes on another run (seen with Codex 0.179, cause unknown). Run `codex.py` against `main` too, so a denied case is not read as a failure of the change.
