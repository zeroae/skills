#!/usr/bin/env python3
"""zae's SessionStart hook: lists zae's skills with the rule to check them
before acting, and tells the session where its issue tracker, triage labels,
domain docs and conventions are described.

The skill list is grouped by stage. A skill only the user can start is marked
(u), read from its own frontmatter, and a skill whose folder is missing is
left out.

Matt Pocock's skills expect that to "have been provided to you", which
`setup-matt-pocock-skills` otherwise writes into each repo. This prints the
same block, pointing at the plugin's own references, so no repo needs setup.
A repo that has its own `docs/agents/<file>` gets that file instead, summed up
by the file's own first heading, never by zae's default line. In Claude Code
it stays quiet where the repo's settings, shared and local, enable foresight.

Last comes the tool check: in Claude Code, for each language, whether
the language-server plugin is enabled and its server is on PATH, and, in a
repo with tags, whether release notes can be made. It prints only what is
missing, each with the command that fixes it, and installs nothing.

Antigravity runs the hook from the plugin's folder with `--host antigravity`
and says on stdin where the session works; only that host reads stdin.

Nothing here may fail a session: any error reads as "not a repo" or "no
settings", and the hook exits 0.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

TIMEOUT_S = 5
# How long Antigravity's payload may take to arrive in full.
PAYLOAD_S = 2.0
OVERRIDABLE = ("issue-tracker.md", "triage-labels.md", "domain.md")
# Each section: its title, the reference file, and zae's own one-line summary.
SECTIONS = (
    ("Issue tracker", "issue-tracker.md", "GitHub issues, through `gh`."),
    ("Triage labels", "triage-labels.md", "`triage:` labels."),
    ("Domain docs", "domain.md", "Single context: `GLOSSARY.md` at the repo root, ADRs in `docs/adr/`."),
    ("Conventions", "conventions.md", "Commit and pull request titles, closing words, merging, release notes, labels and issue types."),
)

# Each stage's skills, in the order of the flow, each with a one-line summary.
STAGES = (
    ("Plan", (
        ("wayfinder", "chart a foggy, many-session effort as a map of decision tickets"),
        ("grill-with-docs", "sharpen an idea by interview, recording the glossary and ADRs"),
        ("grilling", "the interview itself, with no paper trail"),
        ("prototype", "throwaway code that answers one design question"),
        ("research", "read primary sources into a cited note"),
        ("to-spec", "turn the conversation or a finished map into specs"),
        ("to-tickets", "split a spec into tickets with blocking links"),
        ("triage", "sort and place issues someone else opened"),
    )),
    ("Build", (
        ("implement", "one ticket, built and reviewed"),
        ("implement-spec", "a spec's tickets to one pull request"),
        ("tdd", "one red-green slice at a time"),
        ("diagnosing-bugs", "a hard bug, with a tight feedback loop first"),
        ("codebase-design", "the deep-module vocabulary"),
        ("domain-modeling", "the glossary and ADRs"),
    )),
    ("Review and ship", (
        ("review", "review a branch, sized to the change"),
        ("council", "a review by three models of different providers"),
        ("receiving-code-review", "give each review finding one outcome"),
        ("pr", "a pull request's title and body"),
        ("babysit-pr", "watch a pull request through CI and review bots"),
        ("leaving-pr-comments", "format a comment posted on GitHub"),
        ("close-spec", "check a built spec's stories in the real app, and close it on sign-off"),
    )),
    ("Helpers", (
        ("what-now", "which skill fits"),
        ("handoff", "a portable note for another session"),
        ("wait-what", "re-pitch a message that did not land"),
        ("wizard", "a script for steps only a human can take"),
        ("writing-for-agents", "writing skills and agent documents"),
        ("unslop", "cut AI tells from any writing"),
    )),
)
CLAUDE_RULE = (
    "Before you act on a request (a reply, a question back, a file read), check whether a skill below fits it. "
    "If one might, call the Skill tool with its full `zae:` name and follow it; it overrides your habits, and "
    "the user's own instructions override it. Never follow a skill from memory: the copy you remember has drifted.\n\n"
    'Not sure which fits? Call the Skill tool with "zae:what-now", the map of the flow. (u) marks a skill only '
    "the user can start, by typing its slash command. When one fits the request, do not do its work by your own "
    "habits: tell the user the command to type, with its argument, and stop."
)
CODEX_RULE = (
    "Before you act on a request, check whether a skill below fits it. "
    "For a matching skill, read and follow its SKILL.md from the Codex skill list. "
    "Use the full `zae:` name, including when one skill names another. "
    "If unsure, read `zae:what-now`. The user's instructions take precedence.\n\n"
    "(u) marks a skill only the user can start. Unless the user explicitly selected it, "
    "show the exact mention with its argument (for example `$zae:implement 13`) and stop."
)
ANTIGRAVITY_RULE = (
    "Before you act on a request, check whether a skill below fits it. "
    "For a matching skill, read and follow its SKILL.md from the available skills list "
    "(in Antigravity, skills are registered without the `zae:` prefix, so `zae:tdd` is `tdd`). "
    "When you name a skill to the user, write it as they type it, such as `close-spec`, "
    "even where a SKILL.md puts `zae:` before the name. "
    "If unsure, read `what-now`. The user's instructions take precedence.\n\n"
    "(u) marks a skill only the user can start, by typing its slash command. Unless the user explicitly "
    "invoked it, do not do its work by your own habits: show the exact command with its argument "
    "(for example `/implement 13`) and stop."
)
RULES = {"claude": CLAUDE_RULE, "codex": CODEX_RULE, "antigravity": ANTIGRAVITY_RULE}

# Each language: the files that mark it, at the repo root or one folder down,
# then the plugin of `claude-plugins-official`, its server and the command
# that installs the server (from the plugin's own README).
LANGUAGES = (
    ("Rust", ("Cargo.toml",), "rust-analyzer-lsp", "rust-analyzer", "rustup component add rust-analyzer"),
    ("Python", ("pyproject.toml", "setup.py", "requirements.txt"), "pyright-lsp", "pyright-langserver",
     "npm install -g pyright"),
    ("TypeScript", ("tsconfig.json",), "typescript-lsp", "typescript-language-server",
     "npm install -g typescript-language-server typescript"),
    ("Go", ("go.mod",), "gopls-lsp", "gopls", "go install golang.org/x/tools/gopls@latest"),
)
SKIPPED = ("node_modules", "vendor", "target", "dist", "build")
TOOLS_RULE = (
    "Tell the user about these once, in your first reply, each with its command, then carry on with the "
    "request. Do not install them yourself."
)


def detect_host(argv: list[str] | tuple[str, ...] = ()) -> str:
    """Antigravity's command passes --host antigravity; Codex sets PLUGIN_ROOT."""
    if list(argv[:2]) == ["--host", "antigravity"]:
        return "antigravity"
    return "codex" if os.environ.get("PLUGIN_ROOT") else "claude"


def read_payload(limit_s: float = PAYLOAD_S) -> dict:
    """Antigravity's JSON payload from stdin. A thread reads until the JSON parses
    or stdin ends; after limit_s the hook goes on without it, so a host that
    leaves stdin open cannot hang the hook. Works on every platform."""
    found: dict = {}
    done = threading.Event()

    def read() -> None:
        raw = b""
        try:
            while chunk := os.read(sys.stdin.fileno(), 65536):
                raw += chunk
                try:
                    data = json.loads(raw)
                except ValueError:
                    continue
                if isinstance(data, dict):
                    found.update(data)
                break
        except Exception:
            pass
        done.set()

    threading.Thread(target=read, daemon=True).start()
    # found is written before done is set, so only a finished read is used.
    return found if done.wait(limit_s) else {}


def workspace_repo(payload: dict) -> Path | None:
    """The repo of the session's cwd, else of its first workspace that is one.
    Only absolute paths count: never the hook's own cwd, which in Antigravity
    is the plugin's folder."""
    workspaces = payload.get("workspacePaths")
    candidates = [payload.get("cwd"), *(workspaces if isinstance(workspaces, list) else [])]
    for entry in candidates:
        if isinstance(entry, str) and Path(entry).is_absolute():
            repo = repo_root(Path(entry))
            if repo is not None:
                return repo
    return None


def user_only(skill_file: Path) -> bool | None:
    """Whether only the user can start the skill; None when it cannot be read."""
    try:
        front = skill_file.read_text().split("---", 2)[1]
    except (OSError, UnicodeDecodeError, IndexError):
        return None
    return any(line.replace(" ", "") == "disable-model-invocation:true" for line in front.splitlines())


def skill_list(plugin_root: Path, host: str | None = None) -> str:
    resolved = host or detect_host()
    prefix = "" if resolved == "antigravity" else "zae:"
    parts = ["# zae: skills first", RULES[resolved]]
    for stage, skills in STAGES:
        lines = []
        for name, summary in skills:
            mark = user_only(plugin_root / "skills" / name / "SKILL.md")
            if mark is not None:
                lines.append(f"- `{prefix}{name}`{' (u)' if mark else ''}: {summary}")
        if lines:
            parts.append(stage + "\n" + "\n".join(lines))
    return "\n\n".join(parts)


def repo_root(cwd: Path | None = None) -> Path | None:
    cmd = ["git", *(["-C", str(cwd)] if cwd is not None else []), "rev-parse", "--show-toplevel"]
    try:
        run = subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT_S)
    except (OSError, ValueError, subprocess.SubprocessError):  # ValueError: a NUL in the path
        return None
    return Path(run.stdout.strip()) if run.returncode == 0 and run.stdout.strip() else None


def merged_plugins(files: list[Path]) -> dict[str, object]:
    """`enabledPlugins` of the settings files, the later ones winning. A file that
    is missing or unreadable is skipped."""
    merged: dict[str, object] = {}
    for path in files:
        try:
            plugins = json.loads(path.read_text()).get("enabledPlugins")
        except (OSError, ValueError, AttributeError):
            continue
        if isinstance(plugins, dict):
            merged.update(plugins)
    return merged


def main_checkout(repo: Path) -> Path | None:
    """The main checkout of the linked worktree repo; None when repo is not one."""
    if not (repo / ".git").is_file():
        return None
    try:
        run = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "--git-common-dir"], capture_output=True, timeout=TIMEOUT_S
        )
    except (OSError, subprocess.SubprocessError):
        return None
    common = (repo / os.fsdecode(run.stdout.strip())).resolve()  # a path need not be UTF-8
    # A submodule's `.git` is a file too, but its git folder is not named `.git`.
    return common.parent if run.returncode == 0 and common.name == ".git" else None


def repo_settings(repo: Path) -> list[Path]:
    """The repo's own settings files, the later ones winning: the shared one, then the
    local one. Claude Code keeps a worktree's local settings in the main checkout, and
    reads a file left in the worktree below that one."""
    main = main_checkout(repo)
    local = [root / ".claude" / "settings.local.json" for root in (repo, main) if root is not None]
    return [repo / ".claude" / "settings.json", *local]


def foresight_enabled(repo: Path, host: str | None = None) -> bool:
    """Whether the repo's own settings enable foresight. The user's settings do not
    count: they would silence zae in every repo."""
    if (host or detect_host()) != "claude":
        return False
    return any(name.startswith("foresight@") and on for name, on in merged_plugins(repo_settings(repo)).items())


def first_heading(path: Path) -> str:
    try:
        for line in path.read_text().splitlines():
            if line.startswith("# "):
                return line[2:].strip()
    except (OSError, UnicodeDecodeError):
        pass
    return ""


def context(repo: Path | None, plugin_root: Path, host: str | None = None) -> str:
    resolved = host or detect_host()
    if repo is not None and foresight_enabled(repo, resolved):
        return ""
    parts = [skill_list(plugin_root, resolved), "## Agent skills (zae)"]
    for title, name, summary in SECTIONS:
        own = repo / "docs" / "agents" / name if repo is not None and name in OVERRIDABLE else None
        if own is not None and own.is_file():
            heading = first_heading(own)
            summary, path = (f"This repo's own: {heading}." if heading else "This repo's own."), own
        else:
            path = plugin_root / "references" / name
        parts.append(f"### {title}\n\n{summary} See `{path}`.")
    return "\n\n".join(parts) + "\n"


def folders(repo: Path) -> list[Path]:
    """The repo root and the folders one level down that hold the repo's own code."""
    try:
        below = [
            child for child in sorted(repo.iterdir())
            if child.is_dir() and not child.name.startswith(".") and child.name not in SKIPPED
        ]
    except OSError:
        below = []
    return [repo, *below]


def languages(repo: Path) -> list[tuple[str, str, str, str]]:
    """The languages the repo is written in, each with its plugin, server and install command."""
    where = folders(repo)
    found = []
    for name, markers, plugin, server, install in LANGUAGES:
        marked = any((folder / marker).is_file() for folder in where for marker in markers)
        if not marked and name == "TypeScript":
            marked = any(mentions_typescript(folder / "package.json") for folder in where)
        if marked:
            found.append((name, plugin, server, install))
    return found


def mentions_typescript(package_json: Path) -> bool:
    try:
        return '"typescript"' in package_json.read_text()
    except (OSError, UnicodeDecodeError):
        return False


def enabled_plugins(repo: Path) -> set[str]:
    """Plugin names turned on for this repo: user settings, then the repo's, then its local ones."""
    home = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    merged = merged_plugins([home / "settings.json", *repo_settings(repo)])
    return {name.split("@")[0] for name, on in merged.items() if on}


def has_tags(repo: Path) -> bool:
    try:
        run = subprocess.run(
            ["git", "-C", str(repo), "tag", "--list"], capture_output=True, timeout=TIMEOUT_S
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return run.returncode == 0 and bool(run.stdout.strip())


def tools(repo: Path | None, host: str | None = None) -> str:
    """What is missing here, each with the command that fixes it; empty when nothing is."""
    resolved = host or detect_host()
    if repo is None or foresight_enabled(repo, resolved):
        return ""
    missing = []
    if resolved == "claude":
        enabled = enabled_plugins(repo)
        for name, plugin, server, install in languages(repo):
            if plugin not in enabled:
                missing.append(
                    f"- {name}: the `{plugin}` plugin is not enabled. `/plugin install {plugin}@claude-plugins-official`"
                )
            if shutil.which(server) is None:
                missing.append(f"- {name}: `{server}` is not on PATH. `{install}`")
    if has_tags(repo) and shutil.which("git-cliff") is None and shutil.which("uvx") is None:
        missing.append("- Release notes: neither `git-cliff` nor `uvx` is on PATH. `pip install git-cliff`")
    if not missing:
        return ""
    return "\n\n".join(["## Tools missing here", TOOLS_RULE, "\n".join(missing)]) + "\n"


def checked_tools(repo: Path | None, host: str | None = None) -> str:
    try:
        return tools(repo, host)
    except Exception:  # a failed check reads as nothing missing, and the rest still prints
        return ""


def format_output(text: str, host: str) -> dict:
    if host == "antigravity":
        return {"injectSteps": [{"systemMessage": {"systemMessage": text}}]}
    return {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}


def main(argv: list[str] | None = None) -> int:
    try:
        host = detect_host(sys.argv[1:] if argv is None else argv)
        root = os.environ.get("PLUGIN_ROOT") or os.environ.get("CLAUDE_PLUGIN_ROOT")
        plugin_root = Path(root) if root else Path(__file__).resolve().parent.parent
        repo = workspace_repo(read_payload()) if host == "antigravity" else repo_root()
        text = context(repo, plugin_root, host)
        if text:
            found = checked_tools(repo, host)
            text += "\n" + found if found else ""
            print(json.dumps(format_output(text, host)))
    except Exception:  # a hook must never fail the session
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
