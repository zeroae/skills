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

Last, when a session is newly started, comes the tool check: in Claude Code,
for each language, whether the language-server plugin is enabled and
installed and its server will start, and, in a repo with tags, whether
release notes can be made. It prints only what is missing, each with the
command that fixes it or the install page, and installs nothing.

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
# How long rustup and go may take to answer, so that the checks after them keep their time.
RUSTUP_S = 3.0
GO_S = 1.0
# What `rustup which` says when the server is not there: its component is missing, or the
# whole toolchain is. rustup 1.25 to 1.29 word it in these ways; any other error leaves open
# whether the server would start.
NOT_THERE = (
    "not a file", "unknown binary", "not installed", "nonexistent rust version", "no release found",
    "malformed manifest date",
)
NO_TOOLCHAIN = "no default is configured"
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
        ("retro", "what to change in the agent's environment after a session"),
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


class Language(NamedTuple):
    name: str
    markers: tuple[str, ...]  # the files that mark it
    plugin: str  # of `claude-plugins-official`
    server: str
    command: str  # installs the server; from the plugin's own README
    page: str  # how to install the server by other means


LANGUAGES = (
    Language(
        "Rust", ("Cargo.toml",), "rust-analyzer-lsp", "rust-analyzer", "rustup component add rust-analyzer",
        "https://rust-analyzer.github.io/book/installation.html",
    ),
    Language(
        "Python", ("pyproject.toml", "setup.py", "requirements.txt"), "pyright-lsp", "pyright-langserver",
        "npm install -g pyright", "https://microsoft.github.io/pyright/#/installation",
    ),
    Language(
        "TypeScript", ("tsconfig.json",), "typescript-lsp", "typescript-language-server",
        "npm install -g typescript-language-server typescript",
        "https://github.com/typescript-language-server/typescript-language-server#installing",
    ),
    Language(
        "Go", ("go.mod",), "gopls-lsp", "gopls", "go install golang.org/x/tools/gopls@latest",
        "https://go.dev/gopls/",
    ),
)
# Each of these installs git-cliff outside the system's Python, which may refuse `pip install`.
GIT_CLIFF = (
    "uv tool install git-cliff", "pipx install git-cliff", "brew install git-cliff", "npm install -g git-cliff",
)
GIT_CLIFF_PAGE = "https://git-cliff.org/docs/installation/"
SKIPPED = ("node_modules", "vendor", "target", "dist", "build")
TOOLS_RULE = (
    "Tell the user about these once, in your first reply, each with its command or install page, then "
    "carry on with the request. Do not install them yourself."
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
    git, so a slow git cannot hide which settings count. folder need not exist, and a
    `.git` that cannot be read counts as none: `os.path.isfile` answers no, where
    `Path.is_file` raises up to Python 3.13."""
    for root in (folder, *folder.parents):
        dot_git = root / ".git"
        if os.path.isfile(dot_git / "HEAD"):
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
    stays the same after a `cd`. Only once the session moved to another worktree of the
    same repo do that one's settings count. Then, and when no project is named, it is
    the root of the checkout that folder is in."""
    root, main = checkout(folder)
    if project is not None:
        project_root, project_main = checkout(project)
        if main is None or main != project_main or root == project_root:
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


def plugin_record(name: str) -> dict:
    """One of Claude Code's own records about plugins; empty when it cannot be read."""
    root = Path(os.environ.get("CLAUDE_CODE_PLUGIN_CACHE_DIR") or config_folder() / "plugins")
    try:
        record = json.loads((root / name).read_text())
    except (OSError, ValueError):
        return {}
    return record if isinstance(record, dict) else {}


def in_local_folder(plugin: str) -> bool:
    """Whether plugin (`name@marketplace`) lies in a marketplace that was added from a
    local folder. Claude Code loads it from there, without a record of an install. A
    plugin that such a marketplace takes from elsewhere does need one."""
    name, _, marketplace = plugin.partition("@")
    try:
        known = plugin_record("known_marketplaces.json")[marketplace]
        kind, folder = known["source"]["source"], Path(known["installLocation"])
        if kind not in ("directory", "file"):
            return False
        file = Path(known["source"]["path"]) if kind == "file" else folder / ".claude-plugin" / "marketplace.json"
        catalogue = json.loads(file.read_text())
        source = next(entry["source"] for entry in catalogue["plugins"] if entry["name"] == name)
        bases = (folder, folder / ((catalogue.get("metadata") or {}).get("pluginRoot") or ""))
        return isinstance(source, str) and any((base / source).is_dir() for base in bases)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, StopIteration):
        return False


def installed(plugin: str, session: Session) -> bool:
    """Whether Claude Code has plugin (`name@marketplace`) for this session: it lies in a
    local folder's marketplace, or the record has an install that counts here. That is
    one for every project, or one made in this repo, from any of its folders and
    worktrees. Outside a repo, one made in the start folder."""
    if in_local_folder(plugin):
        return True
    plugins = plugin_record("installed_plugins.json").get("plugins")
    entries = plugins.get(plugin) if isinstance(plugins, dict) else None
    for entry in entries if isinstance(entries, list) else []:
        if not isinstance(entry, dict):
            continue
        if entry.get("scope") in ("user", "managed"):
            return True
        try:
            where = Path(entry["projectPath"])
            if not where.is_absolute():
                continue
            where = where.resolve()
        except (OSError, RuntimeError, ValueError, KeyError, TypeError):
            continue  # ValueError: a NUL in the path; RuntimeError: a loop of links, up to Python 3.12
        if where == session.start or session.main is not None and checkout(where)[1] == session.main:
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
        if own is not None and os.path.isfile(own):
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


def languages(session: Session) -> list[Language]:
    """The languages of the start folder, of the repo's root and of the folders one level down."""
    where = [session.start] if session.start is not None else []
    where += folders(session.repo) if session.repo is not None else []
    found = []
    for language in LANGUAGES:
        marked = any(os.path.isfile(folder / marker) for folder in where for marker in language.markers)
        if not marked and language.name == "TypeScript":
            marked = any(mentions_typescript(folder / "package.json") for folder in where)
        if marked:
            found.append(language)
    return found


def mentions_typescript(package_json: Path) -> bool:
    try:
        return '"typescript"' in package_json.read_text()
    except (OSError, UnicodeDecodeError):
        return False


def choices(plugin: str, session: Session) -> dict[str, object]:
    """What the settings files say about plugin, by marketplace (`name@marketplace`): the
    user's settings, then the project's."""
    merged = merged_plugins([config_folder() / "settings.json", *project_settings(session)])
    return {name: on for name, on in merged.items() if name.partition("@")[0] == plugin}


def plugin_gap(plugin: str, enabled: list[str], session: Session) -> str:
    """Why plugin is not there, with the command that fixes it; empty when it is. enabled
    has its full names that are turned on."""
    if any(installed(name, session) for name in enabled):
        return ""
    known = plugin_record("known_marketplaces.json")
    official = f"{plugin}@claude-plugins-official"
    name = next((name for name in enabled if name.partition("@")[2] in known), official)
    state = "enabled and not installed" if enabled else "not enabled in your settings files"
    return f"the `{plugin}` plugin is {state}. `/plugin install {name}`"


def fix(commands: tuple[str, ...], page: str) -> str:
    """The first command whose program is on this machine, else the install page."""
    for command in commands:
        if shutil.which(command.split()[0]):
            return f"`{command}`"
    return f"Install page: {page}"


def rustup_behind(server: str) -> str | None:
    """rustup, when server is its stand-in: a link to it, symbolic or hard, which is on
    PATH whether or not the component is installed."""
    beside = [str(Path(server).parent), str(Path(server).resolve().parent)]
    for rustup in (*(shutil.which("rustup", path=folder) for folder in beside), shutil.which("rustup")):
        if rustup and os.path.samefile(rustup, server) and Path(rustup).resolve().name.startswith("rustup"):
            return rustup
    return None


def analyzer_gap(stand_in: str, rustup: str, language: Language, session: Session) -> str:
    """What is missing behind rustup's stand-in for rust-analyzer; empty when the server is
    there, or rustup's answer leaves it open. rustup answers for the folder it is asked
    from, and installs a toolchain that the folder pins: here it finds no server to
    download one from. Raises TimeoutExpired."""
    limit = time.monotonic() + min(RUSTUP_S, session.time_left())
    env = {**os.environ, "RUSTUP_DIST_SERVER": "file:///nonexistent/zae", "RUSTUP_AUTO_INSTALL": "0"}

    def ask(*command: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            command, cwd=session.start, env=env, stdin=subprocess.DEVNULL, capture_output=True,
            timeout=max(0.0, limit - time.monotonic()),
        )

    answer = ask(rustup, "which", "rust-analyzer")
    said = answer.stderr.decode(errors="replace").lower()
    if answer.returncode == 0 or not any(words in said for words in (*NOT_THERE, NO_TOOLCHAIN)):
        return ""
    # rustup 1.29 falls back to another rust-analyzer on PATH.
    others = (shutil.which("rust-analyzer", path=folder) for folder in os.get_exec_path())
    if any(other and not os.path.samefile(other, stand_in) for other in others):
        if ask(stand_in, "--version").returncode == 0:
            return ""
    command = f"rustup default stable && {language.command}" if NO_TOOLCHAIN in said else language.command
    return (
        "`rust-analyzer` is not installed for the toolchain used here, and the one on PATH is only "
        f"rustup's stand-in. {fix((command,), language.page)}"
    )


def go_programs(session: Session) -> Path:
    """The folder that `go install` puts programs in. go is asked outside any module and
    with its own version, since a module can make it download another one first. When
    it fails, Go's variables and its default say it. Raises TimeoutExpired."""
    gobin, gopath = os.environ.get("GOBIN", ""), os.environ.get("GOPATH", "")
    if go := shutil.which("go"):
        try:
            answer = subprocess.run(
                [go, "env", "GOBIN", "GOPATH"], cwd=Path.home().anchor, env={**os.environ, "GOTOOLCHAIN": "local"},
                stdin=subprocess.DEVNULL, capture_output=True, timeout=min(GO_S, session.time_left()),
            )
            if answer.returncode == 0:
                gobin, gopath = os.fsdecode(answer.stdout).splitlines()
        except (OSError, ValueError):  # ValueError: not two lines
            pass
    return Path(gobin) if gobin else Path(gopath.split(os.pathsep)[0] or Path.home() / "go") / "bin"


def server_gap(language: Language, session: Session) -> str:
    """Why the language server will not start here, with what fixes it; empty when it will,
    or when that is unknown. Raises TimeoutExpired when rustup or go gives no answer."""
    server = language.server
    found = shutil.which(server)
    if found is not None:
        rustup = rustup_behind(found) if language.name == "Rust" else None
        return analyzer_gap(found, rustup, language, session) if rustup else ""
    if language.name == "Go" and shutil.which(server, path=str(folder := go_programs(session))):
        return f"`{server}` is in `{folder}`, which is not on PATH. Add that folder to `PATH`."
    return f"`{server}` is not on PATH. {fix((language.command,), language.page)}"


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
    """What is missing here, each with what fixes it, and what could not be checked in
    time; empty when there is neither, and when the session is not a new one."""
    if session.source not in ("", "startup") or foresight_loads(session):
        return ""
    missing, parts = [], []
    for language in languages(session) if session.host == "claude" else []:
        chosen = choices(language.plugin, session)
        enabled = [name for name, on in chosen.items() if on]
        if not enabled and False in chosen.values():  # turned off: the user does without it
            continue
        gaps = [plugin_gap(language.plugin, enabled, session)]
        try:
            gaps.append(server_gap(language, session))
        except subprocess.TimeoutExpired:
            asked = "go" if language.name == "Go" else "rustup"
            parts.append(f"Not checked, because {asked} took too long: whether `{language.server}` is installed here.")
        missing += [f"- {language.name}: {gap}" for gap in gaps if gap]
    if session.repo is not None and shutil.which("git-cliff") is None and shutil.which("uvx") is None:
        tags = has_tags(session.repo, session.time_left())
        if tags:
            missing.append(
                f"- Release notes: neither `git-cliff` nor `uvx` is on PATH. {fix(GIT_CLIFF, GIT_CLIFF_PAGE)}"
            )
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
