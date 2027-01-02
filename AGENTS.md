# AGENTS.md

## Live evals

Live evals are the eval cases under `plugins/zae/evals/` (run with `claude plugin eval`) and the host evals `plugins/zae/evals/codex.py` and `plugins/zae/evals/antigravity.py`. Each runs real sessions on the owner's accounts. The owner has agreed to these runs: start them without asking.

A change to a skill, a reference or the hook of zae runs all three before its pull request is marked ready:

1. the `claude plugin eval` cases the change affects;
2. `uv run pytest -q plugins/zae/evals/codex.py`;
3. `uv run pytest -q plugins/zae/evals/antigravity.py`.

Run 2 and 3 in full for every such change, also when it looks unrelated to what they test: every session on those hosts starts with the hook's text and the skill list. Put each host's result in the pull request.

- **A host eval fails:** run the same file in a worktree of `main` too (`git worktree add --detach <dir> origin/main`), and give both results in the pull request. Some cases fail now and then on `main` as well.
- **A host eval cannot run** (no login, no CLI, no quota): leave the pull request a draft, and report the eval as a blocker, with the reason.

`codex.py` and `antigravity.py` install the checkout they are in into a temporary home. Leave the owner's own Codex and Antigravity installs as they are.

Run `claude plugin eval` in a clean environment. Started from inside a Claude Code session, it inherits that session's `CLAUDE_CODE_*` variables, and every Bash command in the eval then exits 1 on a read-only `cwd-*` file:

```bash
env -i HOME="$HOME" USER="$USER" LANG=C.UTF-8 PATH="$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin" \
  CLAUDE_CONFIG_DIR="$CLAUDE_CONFIG_DIR" \
  claude plugin eval plugins/zae --case <case> --runs 1 --scaffold --allow-tools Bash \
  --judge-model sonnet --trust-plugin --no-publish --json <out>/r.json --output-dir <out>
```

Keep `--judge-model sonnet`: the default judge, Haiku, fails right answers that end with an offer to the user.

Do not set `TMPDIR` for it: a long temp path breaks the sandbox's socat bridge sockets.

A case that grants Bash runs in Claude Code's OS sandbox, and there is no flag to turn it off. The machine needs:

- `socat` and `bwrap`.
- On Ubuntu 24.04, an AppArmor profile that lets `/usr/bin/bwrap` create user namespaces (`profile bwrap /usr/bin/bwrap flags=(unconfined) { userns, }` in `/etc/apparmor.d/bwrap`), with Ubuntu's `bwrap-userns-restrict` profile disabled. Without them, Bash fails with `apply-seccomp: write /proc/self/setgroups ... Permission denied`.
- No active `credential_process` in `~/.aws/credentials` or `~/.aws/config`. The eval refuses to grant Bash while one is there. A commented-out line is fine (checked with 2.1.358), so look for active ones only: `grep -nE '^[[:space:]]*credential_process' ~/.aws/credentials ~/.aws/config`. No output means that Bash can be granted.

`codex.py` runs under Codex's own sandbox. Inside `codex exec --sandbox read-only`, Codex sometimes answers "Command denied by sandbox", even for `pwd`, and the same case passes on another run (seen with Codex 0.179, cause unknown).
