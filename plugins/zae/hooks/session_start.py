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
by the file's own first heading, never by zae's default line. In a repo
whose Claude settings enable foresight it stays quiet in Claude Code.

Last comes the tool check: in Claude Code, for each language, whether
the language-server plugin is enabled and its server is on PATH, and, in a
repo with tags, whether release notes can be made. It prints only what is
missing, each with the command that fixes it, and installs nothing.

Nothing here may fail a session: any error reads as "not a repo" or "no
settings", and the hook exits 0.
"""
from __future__ import annotations

import json
import os
import select
import shutil
import subprocess
import sys
from pathlib import Path

TIMEOUT_S = 5
# Codex supplies PLUGIN_ROOT as well as the Claude compatibility alias.
CODEX = bool(os.environ.get("PLUGIN_ROOT"))
HOSTS = ("claude", "codex", "antigravity")
ANTIGRAVITY_KEYS = ("conversationId", "artifactDirectoryPath", "workspacePaths", "hookEventName")
OVERRIDABLE = ("issue-tracker.md", "triage-labels.md", "domain.md")
# Each section: its title, the reference file, and zae's own one-line summary.
SECTIONS = (
    ("Issue tracker", "issue-tracker.md", "GitHub issues, through `gh`."),
    ("Triage labels", "triage-labels.md", "`triage:` labels."),
    ("Domain docs", "domain.md", "Single context: `GLOSSARY.md` at the repo root, ADRs in `docs/adr/`."),
    ("Conventions", "conventions.md", "Commit and pull request titles, merging, release notes, labels and issue types."),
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


def detect_host(payload: dict | None = None, cli_host: str | None = None) -> str:
    if cli_host in HOSTS:
        return cli_host
    if isinstance(payload, dict) and any(key in payload for key in ANTIGRAVITY_KEYS):
        return "antigravity"
    if os.environ.get("PLUGIN_ROOT"):
        return "codex"
    return "claude"


def parse_cli_host(argv: list[str]) -> str | None:
    for i, arg in enumerate(argv):
        if arg == "--host" and i + 1 < len(argv) and argv[i + 1] in HOSTS:
            return argv[i + 1]
        if arg.startswith("--host="):
            value = arg.split("=", 1)[1]
            if value in HOSTS:
                return value
    return None


def read_stdin(wait_s: float = 0.05) -> dict:
    """Read a hook JSON payload from stdin if available; empty dict otherwise."""
    try:
        if sys.stdin is None or sys.stdin.isatty():
            return {}
        try:
            fd = sys.stdin.fileno()
        except (AttributeError, OSError, ValueError):
            fd = None
        if fd is not None:
            try:
                ready, _, _ = select.select([fd], [], [], wait_s)
            except (OSError, ValueError):
                ready = [fd]
            if not ready:
                return {}
        raw = sys.stdin.read().strip()
        if not raw:
            return {}
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def payload_cwd(payload: dict) -> Path | None:
    cwd = payload.get("cwd")
    if isinstance(cwd, str) and cwd:
        return Path(cwd)
    workspaces = payload.get("workspacePaths")
    if isinstance(workspaces, list):
        for entry in workspaces:
            if isinstance(entry, str) and entry:
                return Path(entry)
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
    except (OSError, subprocess.SubprocessError):
        return None
    return Path(run.stdout.strip()) if run.returncode == 0 and run.stdout.strip() else None


def foresight_enabled(repo: Path, host: str | None = None) -> bool:
    if (host or detect_host()) != "claude":
        return False
    try:
        settings = json.loads((repo / ".claude" / "settings.json").read_text())
        plugins = settings.get("enabledPlugins") or {}
        return any(name.startswith("foresight@") and on for name, on in plugins.items())
    except (OSError, ValueError, AttributeError):
        return False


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
    merged: dict[str, object] = {}
    for path in (home / "settings.json", repo / ".claude" / "settings.json", repo / ".claude" / "settings.local.json"):
        try:
            plugins = json.loads(path.read_text()).get("enabledPlugins")
        except (OSError, ValueError, AttributeError):
            continue
        if isinstance(plugins, dict):
            merged.update(plugins)
    return {name.split("@")[0] for name, on in merged.items() if on}


def has_tags(repo: Path) -> bool:
    try:
        run = subprocess.run(
            ["git", "-C", str(repo), "tag", "--list"], capture_output=True, text=True, timeout=TIMEOUT_S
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
        cli_host = parse_cli_host(sys.argv[1:] if argv is None else argv)
        payload = read_stdin(wait_s=0.5 if cli_host == "antigravity" else 0.05)
        host = detect_host(payload, cli_host)
        root = os.environ.get("PLUGIN_ROOT") or os.environ.get("CLAUDE_PLUGIN_ROOT")
        plugin_root = Path(root) if root else Path(__file__).resolve().parent.parent
        repo = repo_root(payload_cwd(payload))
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
