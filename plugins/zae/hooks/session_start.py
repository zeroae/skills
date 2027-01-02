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
it stays quiet where foresight is installed and the project's settings, shared
and local, enable it.

Every host describes the session on stdin; `work_out` turns that, once, into
the `Session` that everything else reads: its folders, why it started, and the
one time limit for all of it.

Last comes the tool check: in Claude Code, for each language, whether
the language-server plugin is enabled and its server is on PATH, and, in a
repo with tags, whether release notes can be made. It prints only what is
missing, each with the command that fixes it, and installs nothing.

Antigravity runs the hook from the plugin's folder with `--host antigravity`.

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
import time
from pathlib import Path
from typing import NamedTuple

# How long the whole hook may take; the hosts stop it after 10 seconds.
LIMIT_S = 8.0
# How long the host's payload may take to arrive in full.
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
    """The host's JSON payload from stdin. A thread reads until the JSON parses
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


class Session(NamedTuple):
    """The facts about a session, worked out once by `work_out`."""

    host: str
    start: Path | None  # the folder it started in, whose settings the host reads
    folder: Path | None  # the folder it works in now
    repo: Path | None  # the root of the checkout that folder is in
    main: Path | None  # the main checkout of the repo that start is in
    source: str  # why it started, in the host's words; empty when it does not say
    deadline: float  # on time.monotonic's clock

    def time_left(self) -> float:
        return max(0.0, self.deadline - time.monotonic())


def checkout(folder: Path) -> tuple[Path, Path] | tuple[None, None]:
    """The root of the checkout that folder is in, and its repo's main checkout: the
    same folder, except in a linked worktree. Read from git's files and not asked of
    git, so a slow git cannot hide which settings count. folder need not exist."""
    for root in (folder, *folder.parents):
        dot_git = root / ".git"
        if (dot_git / "HEAD").is_file():
            return root, root
        try:
            pointer = os.fsdecode(dot_git.read_bytes())  # a path need not be UTF-8
        except (OSError, ValueError):  # ValueError: a NUL in the path
            continue
        if not pointer.startswith("gitdir:"):
            continue
        git_dir = root / pointer.removeprefix("gitdir:").strip()
        try:
            common = (git_dir / os.fsdecode((git_dir / "commondir").read_bytes()).strip()).resolve()
        except OSError:  # a submodule, or a repo whose git folder lies elsewhere
            return root, root
        return root, common.parent if common.name == ".git" else common
    return None, None


def usable_folder(entry: object) -> Path | None:
    """entry as a folder, when it is the absolute path of one."""
    try:
        if isinstance(entry, str) and Path(entry).is_absolute() and Path(entry).is_dir():
            return Path(entry).resolve()
    except (OSError, ValueError):  # ValueError: a NUL in the path
        pass
    return None


def working_folder(host: str, payload: dict) -> Path | None:
    """The folder that the host names. Antigravity also lists workspaces, and the
    first folder in a repo wins; its hooks run in the plugin's folder, so the
    hook's own folder counts only on the other hosts."""
    folder = usable_folder(payload.get("cwd"))
    if host != "antigravity":
        try:
            return folder or Path.cwd().resolve()
        except OSError:  # the hook's own folder is gone
            return None
    workspaces = payload.get("workspacePaths")
    named = [folder, *map(usable_folder, workspaces if isinstance(workspaces, list) else [])]
    folders = [entry for entry in named if entry is not None]
    return next((entry for entry in folders if checkout(entry)[0] is not None), folders[0] if folders else None)


def start_folder(folder: Path, project: Path | None) -> Path:
    """The folder the session started in: project, the one Claude Code names, which
    stays the same after a `cd`. It also stays the same after the session moved to a
    worktree, whose settings count from then on: then, and when no project is named,
    it is the root of the checkout that folder is in."""
    root, main = checkout(folder)
    if project is not None:
        project_root, project_main = checkout(project)
        same_checkout = root is not None and root == project_root
        moved = main is not None and main == project_main and not same_checkout
        if same_checkout or (project in (folder, *folder.parents) and not moved):
            return project
    return root or folder


def work_out(host: str, payload: dict, project: str | None = None, deadline: float | None = None) -> Session:
    folder = working_folder(host, payload)
    start = start_folder(folder, usable_folder(project)) if folder is not None else None
    source = payload.get("source")
    return Session(
        host=host,
        start=start,
        folder=folder,
        repo=checkout(folder)[0] if folder is not None else None,
        main=checkout(start)[1] if start is not None else None,
        source=source if isinstance(source, str) else "",
        deadline=time.monotonic() + LIMIT_S if deadline is None else deadline,
    )


def user_only(skill_file: Path) -> bool | None:
    """Whether only the user can start the skill; None when it cannot be read."""
    try:
        front = skill_file.read_text().split("---", 2)[1]
    except (OSError, UnicodeDecodeError, IndexError):
        return None
    return any(line.replace(" ", "") == "disable-model-invocation:true" for line in front.splitlines())


def skill_list(plugin_root: Path, host: str) -> str:
    prefix = "" if host == "antigravity" else "zae:"
    parts = ["# zae: skills first", RULES[host]]
    for stage, skills in STAGES:
        lines = []
        for name, summary in skills:
            mark = user_only(plugin_root / "skills" / name / "SKILL.md")
            if mark is not None:
                lines.append(f"- `{prefix}{name}`{' (u)' if mark else ''}: {summary}")
        if lines:
            parts.append(stage + "\n" + "\n".join(lines))
    return "\n\n".join(parts)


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


def config_folder() -> Path:
    """Claude Code's own folder, with the user's settings and the plugins."""
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


def project_settings(session: Session) -> list[Path]:
    """The project's settings files that Claude Code reads, the later ones winning: the
    start folder's shared and local ones, then the local one of the main checkout. A
    repo in the home folder has no such last file, and the user's own file, which is
    the home folder's shared one, is no project's."""
    if session.start is None:
        return []
    files = [session.start / ".claude" / name for name in ("settings.json", "settings.local.json")]
    if session.main is not None and session.main != Path.home().resolve():
        files.append(session.main / ".claude" / "settings.local.json")
    user = (config_folder() / "settings.json").resolve()
    return [path for path in files if path.resolve() != user]


def installed(plugin: str, session: Session) -> bool:
    """Whether Claude Code's record has an install of plugin (`name@marketplace`) that
    counts in this session: one for every project, or one made in this repo, from any
    of its folders and worktrees. Outside a repo, one made in the start folder."""
    root = Path(os.environ.get("CLAUDE_CODE_PLUGIN_CACHE_DIR") or config_folder() / "plugins")
    try:
        entries = json.loads((root / "installed_plugins.json").read_text())["plugins"].get(plugin)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return False
    for entry in entries if isinstance(entries, list) else []:
        if not isinstance(entry, dict):
            continue
        if entry.get("scope") in ("user", "managed"):
            return True
        where = entry.get("projectPath")
        if isinstance(where, str) and session.start is not None:
            if Path(where) == session.start or session.main is not None and checkout(Path(where))[1] == session.main:
                return True
    return False


def foresight_loads(session: Session) -> bool:
    """Whether the project's settings make Claude Code load foresight. The user's settings
    do not count: they would silence zae in every repo."""
    if session.host != "claude":
        return False
    enabled = merged_plugins(project_settings(session))
    return any(name.startswith("foresight@") and on and installed(name, session) for name, on in enabled.items())


def first_heading(path: Path) -> str:
    try:
        for line in path.read_text().splitlines():
            if line.startswith("# "):
                return line[2:].strip()
    except (OSError, UnicodeDecodeError):
        pass
    return ""


def context(session: Session, plugin_root: Path) -> str:
    if foresight_loads(session):
        return ""
    repo = session.repo
    parts = [skill_list(plugin_root, session.host), "## Agent skills (zae)"]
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


def enabled_plugins(session: Session) -> set[str]:
    """Plugin names turned on for this session: in the user's settings, then in the project's."""
    merged = merged_plugins([config_folder() / "settings.json", *project_settings(session)])
    return {name.split("@")[0] for name, on in merged.items() if on}


def has_tags(repo: Path, limit_s: float) -> bool | None:
    """Whether the repo has tags; None when git did not say within limit_s."""
    try:
        run = subprocess.run(["git", "-C", str(repo), "tag", "--list"], capture_output=True, timeout=limit_s)
    except subprocess.TimeoutExpired:
        return None
    except (OSError, subprocess.SubprocessError):
        return False
    return run.returncode == 0 and bool(run.stdout.strip())


def tools(session: Session) -> str:
    """What is missing here, each with the command that fixes it, and what could not be
    checked in time; empty when there is neither."""
    repo = session.repo
    if repo is None or foresight_loads(session):
        return ""
    missing, parts = [], []
    if session.host == "claude":
        enabled = enabled_plugins(session)
        for name, plugin, server, install in languages(repo):
            if plugin not in enabled:
                missing.append(
                    f"- {name}: the `{plugin}` plugin is not enabled. `/plugin install {plugin}@claude-plugins-official`"
                )
            if shutil.which(server) is None:
                missing.append(f"- {name}: `{server}` is not on PATH. `{install}`")
    if shutil.which("git-cliff") is None and shutil.which("uvx") is None:
        tags = has_tags(repo, session.time_left())
        if tags:
            missing.append("- Release notes: neither `git-cliff` nor `uvx` is on PATH. `pip install git-cliff`")
        if tags is None:
            parts.append("Not checked, because git took too long: whether release notes can be made here.")
    if missing:
        parts = ["## Tools missing here", TOOLS_RULE, "\n".join(missing), *parts]
    return "\n\n".join(parts) + "\n" if parts else ""


def checked_tools(session: Session) -> str:
    try:
        return tools(session)
    except Exception:  # a failed check reads as nothing missing, and the rest still prints
        return ""


def format_output(text: str, host: str) -> dict:
    if host == "antigravity":
        return {"injectSteps": [{"systemMessage": {"systemMessage": text}}]}
    return {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}


def main(argv: list[str] | None = None) -> int:
    deadline = time.monotonic() + LIMIT_S
    try:
        host = detect_host(sys.argv[1:] if argv is None else argv)
        root = os.environ.get("PLUGIN_ROOT") or os.environ.get("CLAUDE_PLUGIN_ROOT")
        plugin_root = Path(root) if root else Path(__file__).resolve().parent.parent
        project = os.environ.get("CLAUDE_PROJECT_DIR") if host == "claude" else None
        session = work_out(host, read_payload(), project, deadline)
        text = context(session, plugin_root)
        if text:
            found = checked_tools(session)
            text += "\n" + found if found else ""
            print(json.dumps(format_output(text, host)))
    except Exception:  # a hook must never fail the session
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
