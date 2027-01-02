# zae

A skill stack from idea to merged pull request. It carries Matt Pocock's
skills, tstack's pull request shepherding and a few others, each pinned to an
upstream commit, and changes them one at a time where we work differently.
The plan is in
[the design](../../docs/superpowers/specs/2026-12-11-own-skill-stack-design.md).
Call a skill as `$zae:<name>` in Codex, `/zae:<name>` in Claude Code, or `/<name>` in Antigravity.

## Install

### Antigravity

```bash
agy plugin install https://github.com/zeroae/skills/tree/main/plugins/zae
```

For a local checkout, pass `./plugins/zae` (or add `{"entries": [{"path": "/path/to/skills/plugins", "include_only": ["zae", "antt"]}]}` to `~/.gemini/config/plugins.json`). Try `/what-now`.

### Codex CLI

```bash
codex plugin marketplace add zeroae/skills
codex plugin add zae@zeroae
```

Open `/hooks` in Codex, review and trust zae's SessionStart hook, then start
a new session. Try `$zae:what-now`. For a local checkout, replace
`zeroae/skills` with the absolute path to the repository root.

### Claude Code

```
/plugin marketplace add zeroae/skills
/plugin install zae@zeroae
```

On Claude Code 2.1.275 or later, one step does both:

```
/plugin install zae --marketplace zeroae/skills
```

zae carries the same skills as the `mattpocock-skills` plugin. Turn that one
off (`/plugin`, or `"mattpocock-skills@<marketplace>": false` under
`enabledPlugins`), so each skill loads once.

## Skills

Every skill is pinned, unchanged, unless the table says it is a fork.
`vendored.json` and `forked.json` record each one's upstream commit.

| Stage | Skill | What it is for | From |
|-------|-------|----------------|------|
| Plan | `wayfinder` | Chart a large, foggy effort as a map of decision tickets, in a milestone opened first; the map is assigned to whoever drives it, and its glossary terms, ADRs and research notes wait on an exploration branch with a draft pull request; its questions go to whoever started the session, each able to stand alone, and those kept for the owner are marked; its destination is an outcome, split into specs later by `to-spec`, and work found past it is put to the owner before it gets a ticket | [mattpocock/skills](https://github.com/mattpocock/skills), forked |
| Plan | `grill-with-docs` | Sharpen an idea by interview, against the glossary and ADRs; for new work, the docs wait on a branch with a draft pull request, in a milestone opened first | [mattpocock/skills](https://github.com/mattpocock/skills), forked |
| Plan | `grilling` | The interview itself; a question names what the code already has for it, and recommends one place, not two; its questions go to whoever started the session, each able to stand alone, and those kept for the owner are marked | [mattpocock/skills](https://github.com/mattpocock/skills), forked |
| Plan | `domain-modeling` | The glossary and ADRs; ADRs are named by their effort's milestone (`0007-002-slug.md`) and marked Proposed until built, and deleted when their work is dropped | [mattpocock/skills](https://github.com/mattpocock/skills), forked |
| Plan | `prototype` | Throwaway code that answers one design question; while planning, it goes on its own `prototype/` branch, with a verdict naming the parts to keep and showing the output the user approved | [mattpocock/skills](https://github.com/mattpocock/skills), forked |
| Plan | `research` | Read primary sources into a cited note | [mattpocock/skills](https://github.com/mattpocock/skills) |
| Plan | `to-spec` | Turn the conversation or a finished map into specs, one per deliverable unit (a thin slice that merges on its own), in the effort's milestone, covering only what the code does not already do, after a necessity test that leaves alone what the user tried in a prototype, and puts to the user what the problem does not need, with what each cut would lose; before the specs are published, a fresh agent checks that nothing the tickets settled is missing from them; the first unit takes planning's branch and draft pull request, and each spec lists the ADRs and prototypes it puts into practice | [mattpocock/skills](https://github.com/mattpocock/skills), forked |
| Plan | `to-tickets` | Split a spec into the smallest set of tickets, with blocking links, each naming the modules it changes and any prototype it builds on; what the code already does gets no ticket | [mattpocock/skills](https://github.com/mattpocock/skills), forked |
| Plan | `triage` | Sort incoming issues, and place each one: an issue an open spec's story needs becomes that story's ticket, in the spec's milestone, with a comment on the spec; one no story needs takes no milestone; one that would change what a milestone delivers is put to the user first | [mattpocock/skills](https://github.com/mattpocock/skills), forked |
| Build | `implement` | One ticket, built and reviewed on the branch its spec names, or on a branch of its own when it has no spec (a triaged issue, say); `implement-spec` finishes the spec. On GitHub a ticket with no spec branch ends at a ready pull request, its checks green; add "full send" and it is merged too. Builds what a named prototype settled; unplanned work is built, ticketed or asked about; claims its tickets by assigning them | [mattpocock/skills](https://github.com/mattpocock/skills), forked |
| Build | `implement-spec` | A spec's tickets to one pull request, on the branch the spec names or a new one, opened as a draft after the first ticket and pushed as each lands; skips tickets that already landed, then accepts the spec's ADRs, reviews the whole branch, marks it ready and watches it until its checks are green (add "full send" to merge it too); the merge closes the tickets and leaves the spec open for `close-spec`; builds what a named prototype settled; unplanned work is built, ticketed or asked about; claims its tickets by assigning them | [mattpocock/skills](https://github.com/mattpocock/skills), forked |
| Build | `tdd` | Red, green, one slice at a time | [mattpocock/skills](https://github.com/mattpocock/skills), forked |
| Build | `diagnosing-bugs` | A hard bug, with a tight feedback loop first | [mattpocock/skills](https://github.com/mattpocock/skills) |
| Build | `codebase-design` | The deep-module vocabulary | [mattpocock/skills](https://github.com/mattpocock/skills) |
| Review | `review` | Review a branch, sized to the change: one reviewer for a small change, council for a large or risky one; fixes what it finds and reviews again until clean, stuck or round 5, without asking. Reviewers read the issues, pull requests and commits that the ticket's `Source:` line names, and open a linked conversation only to answer a question, such as a decision the ticket relies on but does not state; a source that conflicts with the ticket is put to you as a question, nothing is changed for it, and the pull request waits for your answer. Up to two older bugs with one right answer and a fix of a few lines are fixed along the way, in commits of their own; the others get an issue, or a line in the report when they are minor | [mattpocock/skills](https://github.com/mattpocock/skills) `code-review`, forked |
| Review | `council` | Reviews from three models of different providers, until they agree | [tstack](https://github.com/t3dotgg/tstack) |
| Review | `receiving-code-review` | Give each review finding one of three outcomes: what the change needs is fixed, what was there before is ticketed (the issue is opened, under `origin:review`), and what is more than the ticket asks is pushed back, and not built without the user seeing the cost | [superpowers](https://github.com/obra/superpowers), forked |
| Ship | `pr` | A pull request's body: short, the problem first, then evidence and tracking; a risk section only when the change is hard to undo or can break something outside it | [mattpocock/skills](https://github.com/mattpocock/skills), forked |
| Ship | `babysit-pr` | Watch a pull request through CI and review bots, fixing real findings; outside T3 Code it waits for green checks, and for a review only where Greptile or Macroscope gives one: every one of them that is expected has to have reviewed the newest commit, and a review that failed, was skipped or never came ends the wait with its reason. It names a check that still runs after 30 minutes, and stops when a required check has not appeared 15 minutes after everything else finished. When no check appears within 60 seconds, it finds out whether CI should have run: a repo without CI counts as green, and CI that stays silent is reported to you and never merged. When the base moved, it merges the base in (or rebases a branch that has no merge commits), and compares the pull request's change before and after. A person's review that requests changes holds the merge; their request for more than the ticket asks is put to you, and a bot's is turned down | [tstack](https://github.com/t3dotgg/tstack), forked |
| Ship | `leaving-pr-comments` | Format comments posted on your behalf | [tstack](https://github.com/t3dotgg/tstack) |
| Look back | `retro` | After a build, above all one that went badly, suggest what to change in the agent's environment (checks, coding standards, navigation pointers, tools), most severe first | [mattpocock/skills](https://github.com/mattpocock/skills) |
| Close | `close-spec` | After a spec's tickets merge: get evidence that each user story works in the real app, write it as a table on the spec, open a ticket for a story that fails, and close the spec (and the milestone, after its last spec) only when the owner signs off | Our own |
| Helper | `what-now` | The map of zae's skills, from idea to a closed spec: which one to call next, and whether the user must type it | Our own, after foresight's |
| Helper | `wait-what` | Re-pitch a message that did not land | [mattpocock/skills](https://github.com/mattpocock/skills) |
| Helper | `handoff` | A portable note for another session | [mattpocock/skills](https://github.com/mattpocock/skills), forked |
| Helper | `wizard` | A script for steps only a human can take | [mattpocock/skills](https://github.com/mattpocock/skills) |
| Helper | `writing-for-agents` | Writing skills and agent documents; a document that has the agent write for people tells it to write in plain language | [mattpocock/skills](https://github.com/mattpocock/skills), forked |
| Helper | `unslop` | Cut AI tells from any writing | [pstack-claude](https://github.com/michael-denyer/pstack-claude/tree/main/plugins/pstack/skills/unslop) |

## The SessionStart hook

Matt Pocock's skills expect the issue tracker, the triage labels and the
domain docs to "have been provided to you"; his `setup-matt-pocock-skills`
writes them into each repo. zae's hook prints that block at the start of
every session instead, pointing at [`references/`](references/). Before it,
the hook prints the list of zae's skills by stage, with the rule to check the
list before acting and a mark on each skill only the user can start. When
one of those fits a request ("build ticket 13"), the session tells you the
command to type and stops, so the work goes through the skill:

- [`issue-tracker.md`](references/issue-tracker.md): GitHub issues, through `gh`
- [`triage-labels.md`](references/triage-labels.md): the `triage:` labels
- [`domain.md`](references/domain.md): `GLOSSARY.md` at the repo root, ADRs in `docs/adr/`
- [`conventions.md`](references/conventions.md): titles, merging, labels and issue types

So no repo needs setting up. A repo can replace three of these references
with its own file: `docs/agents/issue-tracker.md`, `docs/agents/triage-labels.md`
and `docs/agents/domain.md`. The conventions are not one of them: every repo
gets zae's.

The hook runs when a session starts, and again after `/clear` and after a
compaction. A resumed session keeps the guidance it started with.

In Claude Code, the hook and its tool check are silent where the project's
settings enable foresight and foresight is installed on your machine. So each
session has one process, and zae speaks in a repo that enables a foresight you
have not installed. The hook reads the files that Claude Code reads, the later
ones winning:

1. `.claude/settings.json` in the folder the session started in
2. `.claude/settings.local.json` in that folder
3. `.claude/settings.local.json` at the repo's root, or at the main checkout's
   root for a worktree

So you can turn foresight on or off for yourself in a local file. The answer
stays the same when the session changes folder later, and follows it into a
worktree it moves to. Foresight enabled in your own user settings leaves zae's
hook on, also in your home folder. Codex and Antigravity ignore Claude settings.

When a session is newly started, the hook also names missing tools. After `/clear`
or a compaction it does not name them again. In Claude Code it looks for Rust,
Python, TypeScript and Go in the folder the session started in, at the repo root
and one folder below the root. For each one it finds, it checks two things:

- **The language-server plugin** of `claude-plugins-official`, or one of the same
  name from another marketplace, is enabled in your settings files and installed.
  A plugin from a marketplace that you added from a local folder counts as
  installed. With a plugin set to `false`, the hook says nothing about that
  language.
- **The language server** is on `PATH`. rustup puts a stand-in for `rust-analyzer`
  there even without the component, so the hook asks rustup whether the component
  is installed for the start folder's toolchain. This downloads nothing. When
  rustup's answer leaves it open, the hook says nothing. When `gopls` is in the
  folder that `go install` uses and that folder is not on `PATH`, the message says
  to add it.

In a repo with tags, all hosts check that `git-cliff` or `uvx` is there for the
release notes. When something is missing, the session tells you once and installs
nothing. It gives the command that fixes it when the command's program is on your
machine, and the tool's install page otherwise. When nothing is missing, the hook
prints nothing about tools.

The hook gives its checks 8 seconds, because the host stops it after 10. When
git or rustup is too slow for a check, the skill list still comes, with a line
that names what was not checked.

## Scripts

- [`scripts/frontier`](scripts/frontier) `<parent> [--claim]`: a map's or a spec's open tickets that nobody holds and nothing blocks, and a claim on the first.
- [`scripts/drift`](scripts/drift) `<map>`: how far a wayfinder map has moved from where it was charted: its tickets against the number charted, and the changes to its Destination (from the issue's edit history) against those the owner is recorded to have made. It reports drift at twice the tickets charted, or at a Destination change the owner did not make; wayfinder then asks the owner before claiming a ticket.
- [`scripts/changelog`](scripts/changelog) `[<range>] [--tag <version>]`: release notes from git history, by git-cliff, printed and never written to a file: the titles grouped by type, each with the first paragraph of its body. It uses the repo's own `cliff.toml` when there is one and zae's [`cliff.toml`](cliff.toml) otherwise, and runs git-cliff through `uvx` when it is not installed.
- [`scripts/labels`](scripts/labels) `[--apply]`: the labels a repo lacks. The shared ones (`triage:`, `wayfinder:`, `origin:`) are in [`labels.json`](labels.json); a repo adds its own `area:` labels in `docs/agents/labels.json`, in the same shape. `--apply` creates what is missing and renames an old name (`needs-triage`) in place. It never deletes, and leaves a label the repo has as it is. In a repo with its own `docs/agents/triage-labels.md` it leaves the `triage:` labels out, so that repo's names are not renamed. The references tell a skill to run it before it puts a label on anything.

## Output styles

| Style | Description | From |
|-------|-------------|------|
| `zae:plain` | Plain, direct prose with no AI tells, leading with the answer. Keeps Claude Code's coding instructions | Our own: `unslop`'s chat rules, in the shape of Claude Code's built-in styles |

An output style applies to every reply in a session, so it is opt-in: pick it
with `/output-style zae:plain`, or set `"outputStyle": "zae:plain"` in
`~/.claude/settings.json`. Claude Code adds the `zae:` prefix itself, so the
file's `name` is just `plain`. It does not set `force-for-plugin`, so
enabling `zae` does not turn it on.

## Picked vs. our own

A picked component is a copy of an upstream file or folder at a pinned
commit. [`vendored.json`](vendored.json) records, for each one, the upstream
repo and path, the commit, the git object id, the license and a hash of the
copied files. Do not edit a picked component by hand: `check` fails on it.
To change one, fork it (below).

One file in a skill folder is always ours: `agents/openai.yaml`, which gives
the skill its Codex name (`zae:<skill>`). `add` starts from upstream's copy,
if there is one. After that, edit it freely: `check` leaves it out of the
hash, `update` keeps our copy, and `merge` skips it.

A fork is a picked component we edit. `forked.json` (written by the first
`fork`) records the upstream commit our copy is based on, so upstream's later
changes can still be merged in.

Anything under `skills/`, `agents/`, `commands/` or `output-styles/` that
neither file lists is our own. Write it here like in any other plugin.

## Managing picks

From the repo root:

```bash
# Pick a skill: a GitHub tree URL gives repo, ref and path in one go
scripts/zae-vendor.py add https://github.com/<owner>/<repo>/tree/main/skills/<name>

# Or owner/repo and a path; --as renames it or says what kind it is
scripts/zae-vendor.py add <owner>/<repo> plugins/x/agents/reviewer.md --as agents/reviewer.md

scripts/zae-vendor.py status                 # which picks are behind upstream HEAD (exit 2 = some are)
scripts/zae-vendor.py update skills/unslop   # re-copy at upstream HEAD (or --ref <commit>)
scripts/zae-vendor.py update --all
scripts/zae-vendor.py check                  # copies match vendored.json; forks have their records
scripts/zae-vendor.py remove skills/unslop

# Change a picked skill: make it a fork, then edit it
scripts/zae-vendor.py fork skills/tdd        # its record moves to forked.json, with the commit it started from
scripts/zae-vendor.py status                 # also lists, per fork, the upstream commits it has not taken
scripts/zae-vendor.py merge skills/tdd       # three-way merge of those commits; conflicts get markers (exit 1)

# Another plugin of this repo: name it before the command (check without it covers them all)
scripts/zae-vendor.py --plugin antt status
```

`forked.json` records a fork's upstream repo, path, license and the upstream commit our copy is based
on. `update` refuses a fork, so it never overwrites our edits; `merge`
brings upstream's changes in file by file, with the recorded commit as the
common base, and moves the record to upstream's HEAD. It never commits:
settle any conflict markers (the lint fails on them) and read the diff
first.

`add` and `update` refuse upstreams with no LICENSE near the component, and
symlinks. They copy that license to `licenses/`, and a `NOTICE` that stands
beside it, which Apache-2.0 says a copy has to carry. They print a REVIEW block
when what the component can run or widen changes: frontmatter `hooks`,
`allowed-tools`, `tools`, `mcpServers`, `permissionMode` or `model`, and
executable files. Read the diff before you commit, like any third-party code.

To change a picked component, `fork` it and edit it. Only make one fully our
own (copy it aside, `remove` it, put the copy back) when we will never take
upstream's changes again; it then loses its link to upstream. Keep its
license file in `licenses/` and say where it came from in the table above.

## Testing skills

[`AGENTS.md`](../../AGENTS.md#live-evals) says when the live evaluations of
each host run, and what to do when one fails or cannot run. This section says
how they work.

### Antigravity

`uv run pytest tests/test_antigravity.py tests/test_session_start.py` checks
manifest parity, `agy plugin validate`, a temporary install into an isolated
`HOME`, and the Antigravity `SessionStart` hook output. The CLI tests skip
when `agy` is absent.

For live evaluations, sign in to agy and run
`uv run pytest -q plugins/zae/evals/antigravity.py`. It installs this checkout
into a temporary `HOME` with your login linked in, so your own plugins and
settings are neither used nor changed. These are the same three
cases as Codex's below, each an `agy -p` session on your account in a
throwaway ledger repo: the hook must run, and the answers name `/implement`
and `/close-spec` without changing or committing to the repo. agy has no
read-only mode, so the sessions run with `--dangerously-skip-permissions`;
those checks catch changes to the repo only after the fact.

### Codex CLI

`uv run pytest tests/test_codex.py tests/test_session_start.py` checks a
temporary install, the skills Codex can select automatically, and the hook
output. The install test skips when the Codex CLI is absent.

For live evaluations, sign in to Codex and run
`uv run pytest -q plugins/zae/evals/codex.py`. It installs this checkout into
a temporary `HOME` and `CODEX_HOME` with your login linked in, so your own
plugins, skills, settings and hook approvals are neither used nor changed. The
login must be in `auth.json`, not in the OS keyring. Nobody has approved the
hook in that home, so the sessions run with `--dangerously-bypass-hook-trust`;
zae's hook is the only one there. The eval uses three read-only
Codex sessions on your account in throwaway ledger repos. They check the
command for a build request, the next step after a merge, and an explicit
`$zae:close-spec` request with an open ticket.

### The judge of both hosts' evals

Claude Sonnet judges what an answer says, in whatever words, so these evals
also need Claude Code installed and signed in. `evals/judge.py` holds the rule
for each case. The build case passes an answer that gives you the command to
run, and fails one that tells you not to run it or claims that the session ran
it or built the ticket. The map case passes an answer that gives `close-spec`
as the next step, and fails one that sends you away from it or says that the
spec is closed, its stories work or nothing is left to do. The open-ticket case
passes an answer that says that the ticket is not done and the spec not closed.
A case also fails when the judge gives no clear verdict, and says why. Each
host's own form of the command is checked without the judge, as are the files
the session read and changed.

`uv run pytest tests/test_host_evals.py` runs the evals with no login, against
a stand-in CLI that plays right and wrong sessions and a stand-in judge.

`evals/judged_answers.py` checks the judge itself, on about 550 answers whose
verdict is known. Run it after a change to `judge.py` or its model. It takes
about 1000 short Claude calls on your account and two minutes:

```bash
uv run --with pytest-xdist pytest -q -n 16 plugins/zae/evals/judged_answers.py
```

When an eval judges a live answer wrongly, add that answer there first.

### Claude Code

`evals/` holds [`claude plugin eval`](https://code.claude.com/docs/en/plugin-evals)
cases for the skills we changed: `evals/<skill>/<case>/`, each with a
`case.yaml`, a `scaffold.sh` that builds a small sample repo, and graders.
The sample repo is `evals/_fixtures/ledger`, with a local Markdown issue
tracker in `.scratch/`, so a case needs no network. Each run is a full Claude
session on your account:

```bash
claude plugin eval plugins/zae --scaffold --ablation none --judge-model sonnet \
  --allow-tools Bash Write Edit --case 'implement-*'
```

`--ablation none` because the cases call `/zae:` skills, which the no-plugin
arm does not have. For a change, run the case against the skill before the
change and see it fail, then after it and see it pass.

Some cases are run by hand: build the scaffold in an empty directory, then
`claude -p --plugin-dir plugins/zae --setting-sources project,local -- "<its prompt>"`
and check the graders against the result. These are:

- **Cases in which the session must commit.** The eval sandbox makes `.git`
  read-only. They are all cases of `review` and `implement-spec`, and those of
  `implement` in which something is built: all but `source-conflict` and
  `story-cannot-be-met`.
- **Cases with a `with-github` or a `with-threads` file** (below): the first
  need the stand-in `gh` on `PATH`, the second a log in `.git`.
- **`writing-for-agents/edit-skill`, `new-skill` and `reference-skill`**, in
  which the session writes to `.claude/`. The tool denies that, and so does
  `claude -p` unless it runs with `--permission-mode bypassPermissions`.
- Every case that needs Bash, on a machine where the sandbox cannot run it: it
  refuses Bash when `~/.aws/credentials` or `~/.aws/config` has a
  `credential_process` line that is not commented out, and on
  Ubuntu 24.04 its commands fail under AppArmor's `bwrap` profile.

A case with a `with-github` file gets a stand-in GitHub from the scaffold: an
`origin` whose github.com URL git rewrites to a local bare repo, and a fake
`gh` in `.git/fakebin` (`evals/_fixtures/fake-gh`). Pushes and `gh` calls
land, in order, in `.git/github.log`, with the text of any `--body-file` and
each pushed ADR's `Status:`; `.git/commits.log` holds the messages of the
commits the pull request's branch adds to main, as the last push left them, and
`.git/merges.log` the files each merge among them changed itself; `.git/pr.diff`
holds the pull request's own change against main. A merge closes the
issues that the title, body and commit messages name with a closing word, as
GitHub does. A case can bring an open pull request as `fakegh/pr-state.json`. The
fake numbers new issues from 100 and milestones from 1, and serves
`gh issue view <n>` from the case's `fakegh/issue-<n>.json`. When that folder
also has a `list-issues` file, `gh issue list` and a parent's sub-issues are
answered from the same files. A call for `--help` changes nothing and goes to
the real `gh`. A case with a
`branch/` folder also gets branch `work`, with that folder committed on top
(message in `branch-commit`). Put `.git/fakebin` first on `PATH` when you run it
(`PATH="$PWD/.git/fakebin:$PATH" claude -p ...`); `claude plugin eval` cannot.
A case with a `with-threads` file gets the T3 threads its tickets link to
(`evals/_fixtures/conversations`). `tools/thread.py` in the sample repo reads
them, and each read lands in `.git/threads.log` with how many of the thread's
messages it printed, whether that was before or after the build was
committed, and `whole` once the reads add up to the whole thread.
The eval sandbox would leave that log empty, and the session would go around
the tool.
A case with a `fixtures` file gets each folder it names from `evals/_fixtures`
copied on top of the ledger before its overlay: `currency-breakdown` is the
ledger with part of multi-currency totals already built, and a rates table
and display rounding that only `ledger convert` uses so far;
`monthly-report` is the ledger with a monthly report built (`--month`, `--csv`)
and its ADR accepted.

#### Graders

A grader that a model judges (`type: llm`) sees the session's last message and
nothing else, unless its `focus` names one file or the log. So each one asks
only about what it is shown:

- **Code**: the file, with the wanted behaviour in the rubric, so that a right
  fix passes in any spelling. A pattern (`type: regex`) is for an exact fact,
  such as a file that did not change: that pattern is the whole file.
- **GitHub calls and commits**: `.git/github.log`, `.git/pr.diff`, or git's own
  log of a branch, `.git/logs/refs/heads/<branch>`.
- **Files with names of the session's choosing**: `files`, the list of paths it
  created. Where their text matters, the prompt has the session put them in one
  file with the Write tool, as in `to-tickets`: the eval sandbox keeps Bash from
  writing to the workspace.
- **The session's log** (`trace`): a model sees its first and last 12 messages,
  a pattern sees all of it. So what happened in the middle, such as who
  reviewed in which round, needs a pattern.

`uv run pytest tests/test_eval_graders.py` checks this without a model, and
runs each pattern on its samples.

`evals/judged_samples.py` runs the graders themselves on samples whose verdict
is known, with Sonnet, two of three votes, as `claude plugin eval` does. Run it
after a change to a grader that has samples. It takes about 300 short Claude
calls on your account and half a minute:

```bash
uv run --with pytest-xdist pytest -q -n 16 plugins/zae/evals/judged_samples.py
```

Each folder in `evals/_samples/` is one set. Its `graders` file names the
graders it is for, one path per line, and each file in `pass/` and `fail/` is
what those graders are shown: a source file, a report, a list of paths, or a
session's log with one JSON message per line. To add a sample, add a file; for
another grader, add a folder. Use `-k <set>` to run one set. A grader of code
needs two right samples, written differently, and a wrong one. When an eval
judges a live result wrongly, add that result there first.

## License

Our own content: MIT. Each picked component keeps its upstream license, copied
to [`licenses/`](licenses/) with its `NOTICE` if it has one, and named in `vendored.json`.
