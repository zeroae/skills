import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

from conftest import REPO, git

PLUGIN = REPO / "plugins" / "zae"
HOOK = PLUGIN / "hooks" / "session_start.py"
FORESIGHT = "foresight@foresight-vendored"
GOPLS = "gopls-lsp@claude-plugins-official"
REAL_PATH = os.environ.get("PATH", "")
FILES = ("issue-tracker.md", "triage-labels.md", "domain.md", "conventions.md")


def load_hook():
    spec = importlib.util.spec_from_file_location("zae_session_start", HOOK)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def guidance(folder: Path, plugin: Path = PLUGIN) -> str:
    """The skill list and references for a Claude Code session started in folder."""
    hook = load_hook()
    return hook.context(hook.work_out("claude", {"cwd": str(folder)}, str(folder)), plugin)


def tool_check(folder: Path) -> str:
    """The tool check for a Claude Code session started in folder."""
    hook = load_hook()
    return hook.checked_tools(hook.work_out("claude", {"cwd": str(folder)}, str(folder)))


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    git("init", "-q", cwd=root)
    return root


def paths_in(text: str) -> list[Path]:
    return [Path(word.strip("`.")) for word in text.split() if word.startswith("`/")]


def test_points_to_plugin_references(repo):
    text = guidance(repo)
    paths = paths_in(text)
    assert [p.name for p in paths] == list(FILES)
    for p in paths:
        assert p.parent == PLUGIN / "references" and p.is_file()


def test_repo_docs_agents_wins(repo):
    ours = repo / "docs" / "agents" / "issue-tracker.md"
    ours.parent.mkdir(parents=True)
    ours.write_text("# Issue tracker: GitLab\n")
    paths = paths_in(guidance(repo))
    assert paths[0] == ours
    assert all(p.parent == PLUGIN / "references" for p in paths[1:])


def test_quiet_where_foresight_is_enabled(repo, machine, capsys, monkeypatch):
    settings = repo / ".claude" / "settings.json"
    settings.parent.mkdir()
    settings.write_text(json.dumps({"enabledPlugins": {"foresight@foresight-vendored": True}}))
    assert guidance(repo) == ""
    monkeypatch.chdir(repo)
    monkeypatch.setenv("CLAUDE_PLUGIN_ROOT", str(PLUGIN))
    assert load_hook().main([]) == 0
    assert capsys.readouterr().out == ""


def test_not_a_repo(tmp_path):
    paths = paths_in(guidance(tmp_path))
    assert [p.parent for p in paths] == [PLUGIN / "references"] * 4


@pytest.mark.parametrize("below", [".", "pkg"])
def test_a_git_folder_that_cannot_be_read_is_no_repo(repo, machine, below):
    """Python up to 3.13 raises for a file in such a folder."""
    (repo / below).mkdir(exist_ok=True)
    (repo / "docs/agents").mkdir(parents=True)
    (repo / "docs/agents/domain.md").write_text("# Ours\n")
    (repo / ".git").chmod(0)
    text = says(repo / below)
    (repo / ".git").chmod(0o755)
    assert "# zae: skills first" in text and "Ours" not in text


def test_a_folder_that_cannot_be_read_leaves_the_tool_check_running(repo, machine):
    (repo / "go.mod").write_text("")
    (repo / "secret").mkdir(mode=0)
    text = says(repo)
    (repo / "secret").chmod(0o755)
    assert "- Go: " in text


def test_bad_settings_json(repo):
    settings = repo / ".claude" / "settings.json"
    settings.parent.mkdir()
    settings.write_text("{")
    paths = paths_in(guidance(repo))
    assert len(paths) == 4


def test_main_prints_hook_json(repo):
    run = subprocess.run(
        [sys.executable, str(HOOK)], cwd=repo, capture_output=True, text=True, timeout=30,
        env={**os.environ, "CLAUDE_PLUGIN_ROOT": str(PLUGIN)},
    )
    assert run.returncode == 0
    out = json.loads(run.stdout)["hookSpecificOutput"]
    assert out["hookEventName"] == "SessionStart"
    assert "## Agent skills (zae)" in out["additionalContext"]


def test_main_outside_a_repo_still_prints(tmp_path):
    run = subprocess.run(
        [sys.executable, str(HOOK)], cwd=tmp_path, capture_output=True, text=True, timeout=30,
        env={**os.environ, "CLAUDE_PLUGIN_ROOT": str(PLUGIN)},
    )
    assert run.returncode == 0
    assert "Issue tracker" in json.loads(run.stdout)["hookSpecificOutput"]["additionalContext"]


def section(text: str, title: str) -> str:
    return text.split(f"### {title}\n", 1)[1].split("\n### ", 1)[0]


def test_repo_tracker_summary_comes_from_its_own_file(repo):
    ours = repo / "docs" / "agents" / "issue-tracker.md"
    ours.parent.mkdir(parents=True)
    ours.write_text("<!-- a comment first -->\n# Issue tracker: Local Markdown\n\nIssues live in `.scratch/`.\n")
    tracker = section(guidance(repo), "Issue tracker")
    assert "Local Markdown" in tracker
    assert "GitHub" not in tracker
    assert str(ours) in tracker


def test_every_repo_file_replaces_the_default_summary(repo):
    agents = repo / "docs" / "agents"
    agents.mkdir(parents=True)
    (agents / "triage-labels.md").write_text("# Triage labels: plain names\n")
    (agents / "domain.md").write_text("no heading here\n")
    text = guidance(repo)
    labels, domain = section(text, "Triage labels"), section(text, "Domain docs")
    assert "plain names" in labels and "`triage:` labels" not in labels
    assert "GLOSSARY.md" not in domain and str(agents / "domain.md") in domain
    assert "GitHub issues" in section(text, "Issue tracker")  # no repo file: the default stays


def skills_on_disk() -> dict[str, bool]:
    found = {}
    for path in sorted((PLUGIN / "skills").glob("*/SKILL.md")):
        front = path.read_text().split("---", 2)[1]
        found[path.parent.name] = "disable-model-invocation: true" in front
    return found


def test_lists_every_skill_once_and_marks_the_ones_only_the_user_starts(repo):
    text = guidance(repo)
    listed = re.findall(r"^- `zae:([a-z0-9-]+)`( \(u\))?: \S", text, re.M)
    assert sorted(name for name, _ in listed) == sorted(skills_on_disk())
    assert {name: bool(mark) for name, mark in listed} == skills_on_disk()


def test_the_rule_comes_before_the_list_and_names_what_now(repo):
    text = guidance(repo)
    assert text.startswith("# zae: skills first")
    assert text.index("check whether a skill below fits") < text.index("- `zae:wayfinder`")
    assert '"zae:what-now"' in text


def test_a_skill_whose_folder_is_missing_is_left_out(repo, tmp_path):
    plugin = tmp_path / "plugin"
    (plugin / "skills" / "tdd").mkdir(parents=True)
    (plugin / "skills" / "tdd" / "SKILL.md").write_text("---\nname: tdd\ndescription: x\n---\n")
    (plugin / "skills" / "triage").mkdir()
    (plugin / "skills" / "triage" / "SKILL.md").write_text("---\nname: triage\ndisable-model-invocation: true\n---\n")
    text = guidance(repo, plugin)
    assert "- `zae:tdd`: " in text and "- `zae:triage` (u): " in text
    assert "zae:wayfinder`" not in text and "Review and ship" not in text


def test_a_user_only_skill_that_fits_is_handed_to_the_user(repo):
    text = guidance(repo)
    assert "do not do its work by your own habits: tell the user the command to type, with its argument, and stop" in text


@pytest.fixture
def machine(tmp_path, monkeypatch):
    """A machine with its own home and settings folders and nothing but git on PATH."""
    user = tmp_path / "user"
    user.mkdir()
    monkeypatch.setenv("HOME", str(user))
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    monkeypatch.delenv("CLAUDE_CODE_PLUGIN_CACHE_DIR", raising=False)
    home = tmp_path / "claude-home"
    home.mkdir()
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "git").symlink_to(shutil.which("git"))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(home))
    monkeypatch.setenv("PATH", str(bin_dir))

    def install(name: str) -> None:
        tool = bin_dir / name
        tool.write_text("#!/bin/sh\n")
        tool.chmod(0o755)

    def enable(folder: Path, name: str, on: bool = True, file: str = "settings.json") -> None:
        folder.mkdir(parents=True, exist_ok=True)
        (folder / file).write_text(json.dumps({"enabledPlugins": {name: on}}))

    def record(*entries: dict, plugin: str = FORESIGHT) -> None:
        """Claude Code's record of the installs of plugin, each with its scope."""
        (home / "plugins").mkdir(exist_ok=True)
        (home / "plugins" / "installed_plugins.json").write_text(
            json.dumps({"version": 2, "plugins": {plugin: list(entries)}})
        )

    def marketplace(name: str, source: dict, folder: Path | None = None) -> None:
        """Claude Code's record of a marketplace, with the folder it lies in."""
        (home / "plugins" / "known_marketplaces.json").write_text(
            json.dumps({name: {"source": source, "installLocation": str(folder or home / "plugins" / name)}})
        )

    record({"scope": "user"})
    return type("Machine", (), {
        "user": user, "home": home, "install": staticmethod(install), "enable": staticmethod(enable),
        "record": staticmethod(record), "marketplace": staticmethod(marketplace),
    })


def test_a_missing_plugin_and_server_are_listed_with_their_commands(repo, machine):
    (repo / "go.mod").write_text("module example.com/x\n")
    machine.install("go")
    text = tool_check(repo)
    assert text.startswith("## Tools missing here")
    assert "Do not install them yourself." in text
    assert "`/plugin install gopls-lsp@claude-plugins-official`" in text
    assert "`go install golang.org/x/tools/gopls@latest`" in text


def test_nothing_is_printed_when_nothing_is_missing(repo, machine):
    (repo / "Cargo.toml").write_text("[package]\n")
    machine.install("rust-analyzer")
    machine.enable(machine.home, "rust-analyzer-lsp@claude-plugins-official")
    machine.record({"scope": "user"}, plugin="rust-analyzer-lsp@claude-plugins-official")
    assert tool_check(repo) == ""


def test_only_the_missing_half_is_listed(repo, machine):
    (repo / "Cargo.toml").write_text("[package]\n")
    machine.install("rustup")
    machine.enable(repo / ".claude", "rust-analyzer-lsp@some-other-marketplace")
    machine.record({"scope": "user"}, plugin="rust-analyzer-lsp@some-other-marketplace")
    text = tool_check(repo)
    assert "plugin" not in text
    assert "`rust-analyzer` is not on PATH. `rustup component add rust-analyzer`" in text


def test_a_repo_with_no_known_language_is_quiet(repo, machine):
    (repo / "README.md").write_text("# hi\n")
    assert tool_check(repo) == ""


def test_a_language_one_folder_down_is_found_and_deeper_or_vendored_is_not(repo, machine):
    for folder in ("api", "node_modules", "a/b"):
        (repo / folder).mkdir(parents=True)
    (repo / "api" / "pyproject.toml").write_text("")
    (repo / "node_modules" / "go.mod").write_text("")
    (repo / "a" / "b" / "Cargo.toml").write_text("")
    text = tool_check(repo)
    assert "Python" in text and "Go" not in text and "Rust" not in text


def test_typescript_is_found_by_tsconfig_or_by_package_json(repo, machine):
    (repo / "package.json").write_text('{"devDependencies": {"left-pad": "1"}}')
    assert tool_check(repo) == ""
    (repo / "package.json").write_text('{"devDependencies": {"typescript": "5"}}')
    assert "typescript-lsp" in tool_check(repo)


@pytest.mark.parametrize("server", [True, False])
def test_a_language_whose_plugin_is_set_to_false_gets_no_message(repo, machine, server):
    (repo / "go.mod").write_text("")
    if server:
        machine.install("gopls")
    machine.enable(repo / ".claude", GOPLS)
    assert "`gopls-lsp` plugin" in tool_check(repo)
    machine.enable(repo / ".claude", GOPLS, on=False, file="settings.local.json")
    assert tool_check(repo) == ""


def test_a_plugin_that_no_settings_file_names_is_not_enabled_in_them(repo, machine):
    (repo / "go.mod").write_text("")
    assert (
        "- Go: the `gopls-lsp` plugin is not enabled in your settings files. "
        "`/plugin install gopls-lsp@claude-plugins-official`"
    ) in tool_check(repo)


def test_a_plugin_that_is_enabled_and_not_installed_is_named(repo, machine):
    (repo / "go.mod").write_text("")
    machine.enable(repo / ".claude", GOPLS)
    assert (
        "- Go: the `gopls-lsp` plugin is enabled and not installed. "
        "`/plugin install gopls-lsp@claude-plugins-official`"
    ) in tool_check(repo)
    machine.record({"scope": "project", "projectPath": str(repo)}, plugin=GOPLS)
    assert "plugin" not in tool_check(repo)


def test_the_install_command_names_a_marketplace_that_is_on_the_machine(repo, machine):
    (repo / "go.mod").write_text("")
    machine.enable(repo / ".claude", "gopls-lsp@team")
    assert "`/plugin install gopls-lsp@claude-plugins-official`" in tool_check(repo)
    machine.marketplace("team", {"source": "github", "repo": "team/plugins"})
    assert "`/plugin install gopls-lsp@team`" in tool_check(repo)


# What a session of Claude Code 2.1.358 loaded from a marketplace added from a folder or from
# its marketplace.json, without a record of an install.
@pytest.mark.parametrize("kind", ["directory", "file"])
@pytest.mark.parametrize("entry, loads", [
    ({"source": "./plugins/{name}"}, True),
    ({"source": "{name}", "root": "./plugins"}, True),
    ({"source": "./plugins/gone"}, False),
    ({"source": {"source": "url", "url": "https://example.com/x.git"}}, False),
    (None, False),
])
def test_an_enabled_plugin_of_a_local_folders_marketplace_counts_as_installed(
    repo, machine, tmp_path, kind, entry, loads
):
    (repo / "go.mod").write_text("")
    machine.install("gopls")
    machine.record()
    folder = tmp_path / "mine"
    (folder / ".claude-plugin").mkdir(parents=True)
    catalogue = folder / ".claude-plugin" / "marketplace.json"
    plugins = []
    for name in ("foresight", "gopls-lsp") if entry else ():
        (folder / "plugins" / name).mkdir(parents=True)
        source = entry["source"]
        plugins.append({"name": name, "source": source.format(name=name) if isinstance(source, str) else source})
    catalogue.write_text(json.dumps({"metadata": {"pluginRoot": (entry or {}).get("root", "")}, "plugins": plugins}))
    machine.marketplace("mine", {"source": kind, "path": str(folder if kind == "directory" else catalogue)}, folder)
    machine.enable(repo / ".claude", "gopls-lsp@mine")
    assert (tool_check(repo) == "") == loads
    machine.enable(repo / ".claude", "foresight@mine")
    assert bool(says(repo)) != loads


@pytest.mark.parametrize("known", ["{", "[]", '{"mine": 7}', '{"mine": {"source": {"source": "directory"}}}'])
def test_a_broken_record_of_marketplaces_reads_as_none(repo, machine, known):
    machine.record()
    machine.enable(repo / ".claude", "foresight@mine")
    (machine.home / "plugins" / "known_marketplaces.json").write_text(known)
    assert says(repo)


def test_git_cliff_is_checked_only_in_a_repo_with_tags(repo, machine):
    git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "--allow-empty", "-m", "x", cwd=repo)
    assert tool_check(repo) == ""
    git("tag", "v1", cwd=repo)
    assert "git-cliff" in tool_check(repo)
    machine.install("uvx")
    assert tool_check(repo) == ""


def test_a_name_that_is_not_utf8_leaves_the_tool_check_running(repo, machine):
    (repo / "go.mod").write_text("")
    git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "--allow-empty", "-m", "x", cwd=repo)
    git("tag", os.fsdecode(b"caf\xe9"), cwd=repo)
    text = tool_check(repo)
    assert "`gopls` is not on PATH" in text and "neither `git-cliff` nor `uvx` is on PATH" in text


def test_a_worktree_of_a_checkout_whose_path_is_not_utf8_is_not_silent(tmp_path, machine):
    main, tree = tmp_path / os.fsdecode(b"caf\xe9"), tmp_path / "tree"
    main.mkdir()
    git("init", "-q", cwd=main)
    git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "--allow-empty", "-m", "x", cwd=main)
    git("worktree", "add", "-q", str(tree), cwd=main)
    (tree / "go.mod").write_text("")
    machine.enable(main / ".claude", GOPLS, file="settings.local.json")
    text = tool_check(tree)
    assert "`gopls` is not on PATH" in text and "plugin is enabled and not installed" in text


def test_bad_settings_read_as_no_plugin_enabled(repo, machine):
    (repo / "go.mod").write_text("")
    (machine.home / "settings.json").write_text('["not", "a", "mapping"]')
    (repo / ".claude").mkdir()
    (repo / ".claude" / "settings.json").write_text('{"enabledPlugins": ["gopls-lsp"]}')
    assert "`gopls-lsp` plugin is not enabled" in tool_check(repo)


def test_main_puts_the_missing_tools_last(repo, machine):
    (repo / "go.mod").write_text("")
    run = subprocess.run([sys.executable, str(HOOK)], cwd=repo, capture_output=True, text=True, env=os.environ.copy())
    text = json.loads(run.stdout)["hookSpecificOutput"]["additionalContext"]
    assert text.index("## Agent skills (zae)") < text.index("## Tools missing here")


def test_codex_routes_skills_without_claude_tools(repo, machine):
    (repo / "go.mod").write_text("")
    git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "--allow-empty", "-m", "x", cwd=repo)
    git("tag", "v1", cwd=repo)
    machine.enable(repo / ".claude", "foresight@foresight-vendored")
    # Codex supplies both names for compatibility with Claude plugins.
    run = subprocess.run(
        [sys.executable, str(HOOK)], cwd=repo, capture_output=True, text=True, check=True,
        env={**os.environ, "PLUGIN_ROOT": str(PLUGIN), "CLAUDE_PLUGIN_ROOT": str(PLUGIN)},
    )
    text = json.loads(run.stdout)["hookSpecificOutput"]["additionalContext"]
    assert "$zae:implement" in text and "`zae:close-spec` (u)" in text
    assert "SKILL.md" in text and "Skill tool" not in text
    assert "gopls" not in text and "/plugin install" not in text
    assert "git-cliff" in text


def speaks(repo: Path) -> bool:
    """Whether the hook speaks in a repo that lacks a tool. Its guidance and its
    tool check must agree."""
    (repo / "go.mod").write_text("")
    told, check = guidance(repo), tool_check(repo)
    assert bool(told) == bool(check)
    return bool(told)


def test_foresight_repo_gets_no_tool_check(repo, machine):
    machine.enable(repo / ".claude", FORESIGHT)
    assert not speaks(repo)


def test_foresight_turned_off_in_the_local_settings_lets_the_hook_speak(repo, machine):
    machine.enable(repo / ".claude", FORESIGHT)
    machine.enable(repo / ".claude", FORESIGHT, on=False, file="settings.local.json")
    assert speaks(repo)


def test_foresight_turned_on_only_in_the_local_settings_silences_the_hook(repo, machine):
    machine.enable(repo / ".claude", FORESIGHT, file="settings.local.json")
    assert not speaks(repo)


def test_foresight_in_the_users_own_settings_does_not_silence_the_hook(repo, machine):
    machine.enable(machine.home, FORESIGHT)
    assert speaks(repo)


@pytest.mark.parametrize("broken", ["{", "[]", '{"enabledPlugins": ["foresight"]}', "\udcff"])
@pytest.mark.parametrize(
    "bad, good", [("settings.json", "settings.local.json"), ("settings.local.json", "settings.json")]
)
def test_a_broken_settings_file_leaves_the_other_one_counting(repo, machine, broken, bad, good):
    machine.enable(repo / ".claude", FORESIGHT, file=good)
    (repo / ".claude" / bad).write_bytes(broken.encode(errors="surrogateescape"))
    assert not speaks(repo)


@pytest.fixture
def worktree(repo, tmp_path):
    """A linked worktree of repo."""
    git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "--allow-empty", "-m", "x", cwd=repo)
    linked = tmp_path / "linked"
    git("worktree", "add", "-q", str(linked), cwd=repo)
    return linked


# Claude Code keeps a repo's local settings in its main checkout, and still
# reads a file left in the worktree, below it. The shared file is the worktree's.
def test_in_a_worktree_the_main_checkouts_local_settings_turn_foresight_off(repo, worktree, machine):
    machine.enable(worktree / ".claude", FORESIGHT)
    machine.enable(repo / ".claude", FORESIGHT, on=False, file="settings.local.json")
    assert speaks(worktree)
    machine.enable(worktree / ".claude", FORESIGHT, file="settings.local.json")
    assert speaks(worktree)


def test_in_a_worktree_the_main_checkouts_local_settings_turn_foresight_on(repo, worktree, machine):
    machine.enable(repo / ".claude", FORESIGHT, file="settings.local.json")
    assert not speaks(worktree)


def test_in_a_worktree_its_own_local_settings_count_when_the_main_checkout_has_none(repo, worktree, machine):
    machine.enable(worktree / ".claude", FORESIGHT)
    machine.enable(worktree / ".claude", FORESIGHT, on=False, file="settings.local.json")
    assert speaks(worktree)


def test_antigravity_routes_skills_via_inject_steps(repo, machine):
    (repo / "go.mod").write_text("")
    git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "--allow-empty", "-m", "x", cwd=repo)
    git("tag", "v1", cwd=repo)
    machine.enable(repo / ".claude", "foresight@foresight-vendored")
    ours = repo / "docs" / "agents" / "issue-tracker.md"
    ours.parent.mkdir(parents=True)
    ours.write_text("# Issue tracker: Local\n")

    payload = {
        "conversationId": "conv-123",
        "workspacePaths": [str(repo)],
        "cwd": str(repo),
        "hookEventName": "SessionStart",
    }
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PLUGIN_ROOT"}
    env["PLUGIN_ROOT"] = str(PLUGIN)
    # Antigravity executes hooks with cwd set to the plugin root, not the workspace.
    run = subprocess.run(
        [sys.executable, str(HOOK), "--host", "antigravity"],
        cwd=PLUGIN,
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    out = json.loads(run.stdout)
    assert "hookSpecificOutput" not in out
    text = out["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert "`/implement 13`" in text and "- `close-spec` (u):" in text
    assert "SKILL.md" in text and "Skill tool" not in text and "$zae:" not in text
    assert str(ours) in text
    assert "gopls" not in text and "/plugin install" not in text
    assert "git-cliff" in text


def test_antigravity_non_git_workspace_does_not_pick_up_plugin_repo(tmp_path):
    payload = {
        "conversationId": "conv-789",
        "workspacePaths": [str(tmp_path)],
        "cwd": str(tmp_path),
        "hookEventName": "SessionStart",
    }
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PLUGIN_ROOT"}
    env["PLUGIN_ROOT"] = str(PLUGIN)
    run = subprocess.run(
        [sys.executable, str(HOOK), "--host", "antigravity"],
        cwd=PLUGIN,
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    text = json.loads(run.stdout)["injectSteps"][0]["systemMessage"]["systemMessage"]
    refs = text.split("## Agent skills (zae)", 1)[1]
    paths = paths_in(refs)
    assert [p.parent for p in paths] == [PLUGIN / "references"] * 4
    assert "## Tools missing here" not in text


def run_hook(args, payload, cwd, env, *, close=True, timeout=10):
    """Run the hook with payload on stdin, left open unless close; its JSON output.
    Fails, instead of hanging, when the hook is still running after timeout."""
    # stdout goes to a file, so no pipe buffer can fill while we wait for the exit.
    with tempfile.TemporaryFile("w+") as out:
        proc = subprocess.Popen(
            [sys.executable, str(HOOK), *args], cwd=cwd, env=env,
            stdin=subprocess.PIPE, stdout=out, text=True,
        )
        try:
            try:
                proc.stdin.write(json.dumps(payload))
                proc.stdin.flush()
                if close:
                    proc.stdin.close()
            except BrokenPipeError:  # a host that ignores stdin may exit first
                pass
            proc.wait(timeout=timeout)
            assert proc.returncode == 0
            out.seek(0)
            return json.loads(out.read())
        finally:
            proc.kill()
            proc.wait()
            try:
                proc.stdin.close()
            except BrokenPipeError:
                pass


def host_env(**extra):
    env = {k: v for k, v in os.environ.items() if k not in ("PLUGIN_ROOT", "CLAUDE_PLUGIN_ROOT", "CLAUDE_PROJECT_DIR")}
    return {**env, **extra}


def antigravity(payload, cwd, *, close=True):
    """Run the hook the way Antigravity's hooks.json does; return the injected text."""
    out = run_hook(["--host", "antigravity"], payload, cwd, host_env(PLUGIN_ROOT=str(PLUGIN)), close=close)
    return out["injectSteps"][0]["systemMessage"]["systemMessage"]


def tracker_override(repo):
    ours = repo / "docs" / "agents" / "issue-tracker.md"
    ours.parent.mkdir(parents=True)
    ours.write_text("# Issue tracker: Local\n")
    return ours


def test_antigravity_without_a_workspace_has_no_repo(repo):
    # The hook's own cwd is a repo (in Antigravity, a local checkout of the plugin): it must not be used.
    ours = tracker_override(repo)
    for payload in ({"cwd": "", "workspacePaths": []}, {"cwd": ".", "workspacePaths": "."}, {}):
        assert str(ours) not in antigravity(payload, cwd=repo)


def test_antigravity_falls_back_to_a_workspace_that_is_a_repo(repo, tmp_path):
    ours = tracker_override(repo)
    notes = tmp_path / "notes"
    notes.mkdir()
    payload = {"cwd": str(notes), "workspacePaths": [str(notes), str(repo)]}
    assert str(ours) in antigravity(payload, cwd=PLUGIN)


def test_antigravity_survives_a_malformed_workspace_list(repo):
    ours = tracker_override(repo)
    assert str(ours) in antigravity({"cwd": str(repo), "workspacePaths": 5}, cwd=PLUGIN)


def test_antigravity_does_not_wait_for_stdin_to_close(repo):
    # Had the hook waited for stdin to close, its deadline would pass with no payload, and no repo.
    ours = tracker_override(repo)
    assert str(ours) in antigravity({"cwd": str(repo)}, cwd=PLUGIN, close=False)


def test_antigravity_skips_a_path_git_cannot_take(repo):
    ours = tracker_override(repo)
    assert str(ours) in antigravity({"cwd": "/x\x00y", "workspacePaths": [str(repo)]}, cwd=PLUGIN)


def test_antigravity_names_a_skill_as_the_user_types_it(repo):
    text = antigravity({"cwd": str(repo)}, cwd=PLUGIN)
    assert "When you name a skill to the user, write it as they type it, such as `close-spec`" in text


def bare_names(text):
    """The skills that the text names without `zae:`, as `name` or as a `/name argument` command."""
    return [name for name in skills_on_disk() if f"`{name}`" in text or re.search(rf"`/{name}[` ]", text)]


def test_claude_and_codex_name_every_skill_with_the_prefix(repo):
    for env in (host_env(), host_env(PLUGIN_ROOT=str(PLUGIN))):
        text = run_hook([], {}, repo, env)["hookSpecificOutput"]["additionalContext"]
        assert "full `zae:` name" in text and "as they type it" not in text
        assert bare_names(text) == []


def test_a_checkout_path_is_not_a_bare_skill_name(repo):
    # `/projects` and `/private` start with the name of the skill `pr`.
    for root in ("/projects/skills/plugins/zae", "/private/tmp/zae", "/pr/zae"):
        text = run_hook([], {}, repo, host_env(CLAUDE_PLUGIN_ROOT=root))["hookSpecificOutput"]["additionalContext"]
        assert f"`{root}/" in text
        assert bare_names(text) == []
    assert sorted(bare_names("Type `/close-spec 12`, `/pr` or `tdd`.")) == ["close-spec", "pr", "tdd"]


def says(folder: Path, *, project: Path | None = None, source: str = "startup") -> str:
    """What the hook tells a Claude Code session that started in project (folder,
    when left out) and works in folder; empty when it is silent."""
    payload = {"cwd": str(folder), "hook_event_name": "SessionStart", "source": source}
    run = subprocess.run(
        [sys.executable, str(HOOK)], cwd=folder, input=json.dumps(payload), capture_output=True, text=True,
        timeout=30, check=True,
        env=host_env(CLAUDE_PLUGIN_ROOT=str(PLUGIN), CLAUDE_PROJECT_DIR=str(project or folder)),
    )
    return json.loads(run.stdout)["hookSpecificOutput"]["additionalContext"] if run.stdout else ""


@pytest.fixture
def places(repo, worktree, machine, tmp_path):
    """The folders a session can start in, by name."""
    plain = tmp_path / "plain"
    found = {
        "root": repo, "subfolder": repo / "pkg", "worktree": worktree, "worktree's subfolder": worktree / "pkg",
        "home": machine.user, "plain": plain, "plain's subfolder": plain / "pkg",
    }
    for folder in found.values():
        folder.mkdir(exist_ok=True)
    return found


SHARED, LOCAL = "settings.json", "settings.local.json"


# Each row is what `claude plugin list` of Claude Code 2.1.358 says for the same folders.
@pytest.mark.parametrize("start, files, foresight", [
    ("root", {("root", SHARED): True}, True),
    ("root", {("root", LOCAL): True}, True),
    ("root", {("root", SHARED): True, ("root", LOCAL): False}, False),
    ("subfolder", {("root", SHARED): True}, False),
    ("subfolder", {("root", LOCAL): True}, True),
    ("subfolder", {("subfolder", SHARED): True}, True),
    ("subfolder", {("subfolder", LOCAL): True}, True),
    ("subfolder", {("subfolder", SHARED): True, ("subfolder", LOCAL): False}, False),
    ("subfolder", {("subfolder", LOCAL): True, ("root", LOCAL): False}, False),
    ("worktree", {("worktree", SHARED): True}, True),
    ("worktree", {("root", SHARED): True}, False),
    ("worktree", {("worktree", LOCAL): True, ("root", LOCAL): False}, False),
    ("worktree's subfolder", {("worktree", SHARED): True}, False),
    ("worktree's subfolder", {("worktree", LOCAL): True}, False),
    ("worktree's subfolder", {("worktree's subfolder", SHARED): True}, True),
    ("worktree's subfolder", {("root", LOCAL): True}, True),
    ("home", {("home", SHARED): True}, True),
    ("home", {("home", LOCAL): True}, True),
    ("plain", {("plain", SHARED): True}, True),
    ("plain", {("plain", SHARED): True, ("plain", LOCAL): False}, False),
    ("plain's subfolder", {("plain", SHARED): True, ("plain", LOCAL): True}, False),
])
def test_the_hook_reads_the_settings_claude_code_reads_for_the_start_folder(places, machine, start, files, foresight):
    for (place, file), on in files.items():
        machine.enable(places[place] / ".claude", FORESIGHT, on=on, file=file)
    assert bool(says(places[start])) != foresight


def test_the_users_own_settings_are_no_project_settings_in_the_home_folder(machine, monkeypatch):
    monkeypatch.delenv("CLAUDE_CONFIG_DIR")
    machine.home.rename(machine.user / ".claude")
    machine.enable(machine.user / ".claude", FORESIGHT)
    assert says(machine.user)
    machine.enable(machine.user / ".claude", FORESIGHT, file=LOCAL)
    assert not says(machine.user)


def test_a_repo_in_the_home_folder_lends_its_local_settings_to_no_folder_below(machine):
    git("init", "-q", cwd=machine.user)
    below = machine.user / "pkg"
    machine.enable(machine.user / ".claude", FORESIGHT, file=LOCAL)
    below.mkdir()
    assert says(below)
    assert not says(machine.user)


@pytest.mark.parametrize("start, now", [
    ("root", "subfolder"), ("subfolder", "root"), ("worktree", "worktree's subfolder"), ("plain", "plain's subfolder"),
])
@pytest.mark.parametrize("foresight", [True, False])
def test_the_answer_stays_when_the_session_changed_folder_and_was_compacted(places, machine, start, now, foresight):
    machine.enable(places[start] / ".claude", FORESIGHT, on=foresight)
    machine.enable(places[now] / ".claude", FORESIGHT, on=not foresight)
    assert bool(says(places[start])) != foresight
    assert bool(says(places[now], project=places[start], source="compact")) != foresight


@pytest.mark.parametrize("start", ["root", "plain"])
def test_the_answer_stays_when_the_folder_changed_to_is_a_repo_of_its_own(places, machine, start):
    inner = places[start] / "inner"
    inner.mkdir()
    git("init", "-q", cwd=inner)
    machine.enable(places[start] / ".claude", FORESIGHT)
    assert not says(inner, project=places[start], source="compact")


@pytest.mark.parametrize("start", ["root", "subfolder", "worktree", "plain"])
@pytest.mark.parametrize("to_a_repo", [True, False])
@pytest.mark.parametrize("foresight", [True, False])
def test_the_answer_stays_when_the_session_changed_into_a_folder_elsewhere(places, machine, tmp_path, start, to_a_repo, foresight):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    if to_a_repo:
        git("init", "-q", cwd=elsewhere)
    machine.enable(places[start] / ".claude", FORESIGHT, on=foresight)
    machine.enable(elsewhere / ".claude", FORESIGHT, on=not foresight)
    assert bool(says(elsewhere, project=places[start], source="compact")) != foresight


@pytest.mark.parametrize("where", ["beside", "inside"])
def test_a_session_that_moved_to_a_worktree_follows_the_worktrees_settings(repo, worktree, machine, where):
    if where == "inside":
        worktree = repo / ".claude" / "worktrees" / "x"
        git("worktree", "add", "-q", str(worktree), cwd=repo)
    (worktree / "pkg").mkdir()
    machine.enable(repo / ".claude", FORESIGHT)
    for folder in (worktree, worktree / "pkg"):
        assert says(folder, project=repo, source="compact")
    machine.enable(worktree / ".claude", FORESIGHT)
    machine.enable(repo / ".claude", FORESIGHT, on=False)
    for folder in (worktree, worktree / "pkg"):
        assert not says(folder, project=repo, source="compact")


def project_install(folder: Path, scope: str = "project") -> dict:
    return {"scope": scope, "projectPath": str(folder)}


# Each row is what a session of Claude Code 2.1.358 loaded, with a marketplace from git.
@pytest.mark.parametrize("start, installed_at, foresight", [
    ("root", [], False),
    ("root", ["root"], True),
    ("root", ["elsewhere"], False),
    ("root", ["elsewhere", "root"], True),
    ("root", ["worktree"], True),
    ("worktree", ["root"], True),
    ("worktree's subfolder", ["subfolder"], True),
    ("plain", ["plain"], True),
    ("plain", ["plain's subfolder"], False),
    ("plain's subfolder", ["plain"], False),
])
def test_foresight_enabled_by_the_repo_silences_the_hook_only_where_it_is_installed(
    places, machine, tmp_path, start, installed_at, foresight
):
    places["elsewhere"] = tmp_path / "elsewhere"
    places["elsewhere"].mkdir()
    git("init", "-q", cwd=places["elsewhere"])
    machine.enable(places[start] / ".claude", FORESIGHT)
    machine.record(*(project_install(places[name]) for name in installed_at))
    assert bool(says(places[start])) != foresight


@pytest.mark.parametrize("start", ["root", "plain"])
def test_an_install_recorded_with_a_path_through_a_link_counts(places, machine, tmp_path, start):
    (tmp_path / "link").symlink_to(places[start])
    machine.enable(places[start] / ".claude", FORESIGHT)
    machine.record(project_install(tmp_path / "link"))
    assert not says(places[start])


@pytest.mark.parametrize("where", ["", ".", "loop"])
def test_an_install_recorded_without_a_folder_reads_as_not_installed(places, machine, tmp_path, where):
    (tmp_path / "loop").symlink_to(tmp_path / "loop")
    machine.enable(places["plain"] / ".claude", FORESIGHT)
    machine.record(project_install(tmp_path / "loop" if where == "loop" else where))
    assert says(places["plain"])


def test_an_install_recorded_for_a_deleted_worktree_inside_the_repo_counts(repo, machine):
    machine.enable(repo / ".claude", FORESIGHT)
    machine.record(project_install(repo / ".claude" / "worktrees" / "gone"))
    assert not says(repo)


@pytest.mark.parametrize("record", [
    "{", "[]", '{"plugins": []}',
    json.dumps({"plugins": {FORESIGHT: [7, {"scope": "project"}, {"scope": "project", "projectPath": "/x\0y"}]}}),
])
def test_a_broken_record_of_installs_reads_as_not_installed(repo, machine, record):
    machine.enable(repo / ".claude", FORESIGHT)
    (machine.home / "plugins" / "installed_plugins.json").write_text(record)
    assert says(repo)


def test_the_plugins_folder_can_be_moved(repo, machine, monkeypatch, tmp_path):
    machine.enable(repo / ".claude", FORESIGHT)
    (machine.home / "plugins").rename(tmp_path / "moved")
    assert says(repo)
    monkeypatch.setenv("CLAUDE_CODE_PLUGIN_CACHE_DIR", str(tmp_path / "moved"))
    assert not says(repo)


@pytest.fixture
def slow_git(machine, tmp_path):
    """Makes every git call on PATH take that many seconds longer."""
    def slow(seconds: int) -> None:
        script = tmp_path / "bin" / "git"
        real = script.resolve()
        script.unlink()
        script.write_text(f'#!/bin/sh\n{shutil.which("sleep", path="/usr/bin:/bin")} {seconds}\nexec {real} "$@"\n')
        script.chmod(0o755)
    return slow


NOT_CHECKED = "Not checked, because git took too long: "


@pytest.mark.parametrize("seconds", [3, 30])
def test_slow_git_costs_no_session_the_skill_list(repo, worktree, machine, slow_git, seconds):
    git("tag", "v1", cwd=repo)
    (worktree / "pkg").mkdir()
    slow_git(seconds)
    began = time.monotonic()
    text = says(worktree / "pkg", project=worktree)
    assert time.monotonic() - began < 9.5
    assert "- `zae:tdd`: " in text
    # Every check either gave its answer or is named as not made.
    assert ("neither `git-cliff` nor `uvx`" in text) != (NOT_CHECKED + "whether release notes can be made here" in text)
    assert (NOT_CHECKED in text) == (seconds == 30)


def test_slow_git_does_not_start_zae_beside_foresight(repo, worktree, machine, slow_git):
    machine.enable(worktree / ".claude", FORESIGHT)
    slow_git(30)
    assert not says(worktree)


@pytest.mark.parametrize("extra", [{"CLAUDE_PLUGIN_ROOT": str(PLUGIN)}, {"PLUGIN_ROOT": str(PLUGIN)}])
def test_claude_and_codex_work_in_the_folder_the_host_names(repo, worktree, machine, extra):
    # In the desktop app's worktree sessions the hook runs in the main checkout.
    ours = tracker_override(worktree)
    (worktree / "pkg").mkdir()
    for close in (True, False):
        out = run_hook([], {"cwd": str(worktree / "pkg")}, repo, host_env(**extra), close=close)
        assert str(ours) in out["hookSpecificOutput"]["additionalContext"]


def test_a_host_that_names_no_usable_folder_leaves_the_hooks_own(repo, machine, tmp_path):
    ours = tracker_override(repo)
    for payload in ({}, {"cwd": 5}, {"cwd": "."}, {"cwd": str(tmp_path / "gone")}, {"cwd": "/x\x00y"}):
        text = run_hook([], payload, repo, host_env())["hookSpecificOutput"]["additionalContext"]
        assert str(ours) in text


# rustup's own words, from `rustup which rust-analyzer` of 1.25.2, 1.26.0, 1.27.1, 1.28.2 and 1.29.4,
# with RUSTUP_DIST_SERVER at a path that does not exist.
COMPONENT_MISSING = [
    "error: not a file: '/r/toolchains/stable-aarch64-unknown-linux-gnu/bin/rust-analyzer'",
    "error: unknown binary 'rust-analyzer' in toolchain 'stable-aarch64-unknown-linux-gnu'",
]
TOOLCHAIN_MISSING = [
    "error: toolchain '1.70.0-aarch64-unknown-linux-gnu' is not installed",
    "error: could not download nonexistent rust version `1.70.0-aarch64-unknown-linux-gnu`: could not download file",
    "error: no release found for 'nightly-2024-01-01'",
    "thread 'main' panicked at src/dist/dist.rs:870:40:\nMalformed manifest date: \"\"",
]
NO_TOOLCHAIN = (
    "error: rustup could not choose a version of rustup to run, because one wasn't specified explicitly, "
    "and no default is configured."
)
# A component or target that the repo's toolchain file names is missing, and the server may be there;
# a toolchain file that rustup cannot read.
UNCLEAR = [
    "error: the server unexpectedly provided an obsolete version of the distribution manifest",
    "error: could not parse override file: '/x/rust-toolchain.toml': error parsing override file",
]
ADD_ANALYZER = "`rustup component add rust-analyzer`"


@pytest.fixture
def rustup(machine, tmp_path):
    """Puts a rustup on PATH that gives one answer to `which rust-analyzer`, with its stand-in beside it."""
    bin_dir = tmp_path / "bin"

    def put(answer: str | None, *, link=os.symlink, body: str = "") -> Path:
        """answer is the error it ends with; None when the component is there."""
        reply = "echo /r/bin/rust-analyzer" if answer is None else f"cat >&2 <<'END'\n{answer}\nEND\nexit 1"
        script = bin_dir / "rustup"
        script.write_text(
            '#!/bin/sh\nPATH=/usr/bin:/bin\n'
            f'echo "$PWD|${{0##*/}} $*|$RUSTUP_DIST_SERVER|$RUSTUP_AUTO_INSTALL" >> {tmp_path}/asked\n'
            f'[ "${{0##*/}} $*" = "rustup which rust-analyzer" ] || exit 1\n{body}\n{reply}\n'
        )
        script.chmod(0o755)
        link(script, bin_dir / "rust-analyzer")
        return tmp_path / "asked"

    machine.enable(machine.home, "rust-analyzer-lsp@claude-plugins-official")
    machine.record({"scope": "user"}, plugin="rust-analyzer-lsp@claude-plugins-official")
    return put


@pytest.fixture
def rust_repo(repo):
    (repo / "Cargo.toml").write_text("[package]\n")
    return repo


@pytest.mark.parametrize("link", [os.symlink, os.link])
@pytest.mark.parametrize("answer", COMPONENT_MISSING + TOOLCHAIN_MISSING)
def test_rustups_stand_in_without_the_server_is_named(rust_repo, rustup, link, answer):
    rustup(answer, link=link)
    text = tool_check(rust_repo)
    assert "`rust-analyzer`" in text and "stand-in" in text and ADD_ANALYZER in text
    assert "not on PATH" not in text


@pytest.mark.parametrize("link", [os.symlink, os.link])
def test_rustups_stand_in_with_the_server_behind_it_is_quiet(rust_repo, rustup, link):
    rustup(None, link=link)
    assert tool_check(rust_repo) == ""


@pytest.mark.parametrize("answer", UNCLEAR)
def test_an_answer_from_rustup_that_is_no_no_is_not_reported_as_one(rust_repo, rustup, answer):
    rustup(answer)
    assert tool_check(rust_repo) == ""


def test_without_any_toolchain_the_command_picks_one_first(rust_repo, rustup):
    rustup(NO_TOOLCHAIN)
    assert "`rustup default stable && rustup component add rust-analyzer`" in tool_check(rust_repo)


def test_rustup_is_asked_from_the_start_folder_and_can_reach_no_download_server(rust_repo, rustup):
    asked = rustup(None)
    (rust_repo / "pkg").mkdir()
    tool_check(rust_repo / "pkg")
    folder, command, server, auto_install = asked.read_text().strip().split("|")
    assert folder == str(rust_repo / "pkg") and command == "rustup which rust-analyzer"
    assert server.startswith("file:///") and not Path(server.removeprefix("file://")).exists()
    assert auto_install == "0"


def test_a_rustup_that_does_not_answer_in_time_is_no_no(rust_repo, rustup):
    rustup(COMPONENT_MISSING[0], body="exec sleep 30")
    git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "--allow-empty", "-m", "x", cwd=rust_repo)
    git("tag", "v1", cwd=rust_repo)
    began = time.monotonic()
    text = says(rust_repo)
    assert time.monotonic() - began < 9.5
    assert "Not checked, because rustup took too long: whether `rust-analyzer` is installed here." in text
    assert ADD_ANALYZER not in text
    assert "git-cliff" in text  # the checks after it still have their time


def test_a_server_of_its_own_is_not_asked_about(rust_repo, rustup, tmp_path):
    asked = rustup(COMPONENT_MISSING[0])
    (tmp_path / "bin" / "rust-analyzer").unlink()
    (tmp_path / "bin" / "rust-analyzer").write_text("#!/bin/sh\n")
    (tmp_path / "bin" / "rust-analyzer").chmod(0o755)
    assert tool_check(rust_repo) == "" and not asked.exists()


@pytest.mark.parametrize("falls_back", [True, False])
def test_a_stand_in_that_falls_back_to_another_server_on_path_is_quiet(
    rust_repo, rustup, tmp_path, monkeypatch, falls_back
):
    # rustup 1.29 then starts the next rust-analyzer on PATH; 1.28 and older do not.
    other = tmp_path / "other"
    other.mkdir()
    (other / "rust-analyzer").write_text("#!/bin/sh\n")
    (other / "rust-analyzer").chmod(0o755)
    monkeypatch.setenv("PATH", os.environ["PATH"] + os.pathsep + str(other))
    starts = '[ "${0##*/}" = rust-analyzer ] && exit 0\n' if falls_back else ""
    rustup(COMPONENT_MISSING[0])
    script = tmp_path / "bin" / "rustup"
    script.write_text(script.read_text().replace("PATH=/usr/bin:/bin\n", "PATH=/usr/bin:/bin\n" + starts))
    assert (tool_check(rust_repo) == "") == falls_back


@pytest.mark.skipif(shutil.which("rustup") is None, reason="needs rustup")
@pytest.mark.parametrize("link", [os.symlink, os.link])
def test_the_real_rustup_answers_without_a_download(rust_repo, machine, tmp_path, monkeypatch, link):
    real = tmp_path / "bin" / "rustup"
    shutil.copy(Path(shutil.which("rustup", path=REAL_PATH)).resolve(), real)
    link(real, tmp_path / "bin" / "rust-analyzer")
    machine.enable(machine.home, "rust-analyzer-lsp@claude-plugins-official")
    machine.record({"scope": "user"}, plugin="rust-analyzer-lsp@claude-plugins-official")
    home = tmp_path / "rustup-home"
    for name in ("with", "without"):
        for tool in ("rustc", "rust-analyzer")[: 2 if name == "with" else 1]:
            path = home / "toolchains" / name / "bin" / tool
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("#!/bin/sh\n")
            path.chmod(0o755)
    monkeypatch.setenv("RUSTUP_HOME", str(home))
    monkeypatch.setenv("CARGO_HOME", str(tmp_path / "cargo-home"))
    monkeypatch.delenv("RUSTUP_TOOLCHAIN", raising=False)
    assert "rustup default stable" in tool_check(rust_repo)
    for pinned, named in (("with", False), ("without", True), ("1.70.0", True)):
        (rust_repo / "rust-toolchain.toml").write_text(f'[toolchain]\nchannel = "{pinned}"\n')
        assert (ADD_ANALYZER in tool_check(rust_repo)) == named, pinned
    assert sorted(path.name for path in (home / "toolchains").iterdir()) == ["with", "without"]


@pytest.mark.parametrize("payload, named", [
    ({"source": "startup"}, True), ({}, True), ({"source": None}, True),
    ({"source": "compact"}, False), ({"source": "clear"}, False), ({"source": "resume"}, False),
])
def test_the_missing_tools_are_named_only_when_a_session_is_newly_started(repo, machine, payload, named):
    (repo / "go.mod").write_text("")
    for env in (host_env(), host_env(PLUGIN_ROOT=str(PLUGIN))):
        git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "--allow-empty", "-m", "x", cwd=repo)
        git("tag", "-f", "v1", cwd=repo)
        text = run_hook([], {"cwd": str(repo), **payload}, repo, env)["hookSpecificOutput"]["additionalContext"]
        assert "zae:tdd" in text
        assert ("## Tools missing here" in text) == named


@pytest.mark.parametrize("marker, server, program, command, page", [
    ("Cargo.toml", "rust-analyzer", "rustup", "rustup component add rust-analyzer",
     "https://rust-analyzer.github.io/book/installation.html"),
    ("setup.py", "pyright-langserver", "npm", "npm install -g pyright",
     "https://microsoft.github.io/pyright/#/installation"),
    ("tsconfig.json", "typescript-language-server", "npm", "npm install -g typescript-language-server typescript",
     "https://github.com/typescript-language-server/typescript-language-server#installing"),
    ("go.mod", "gopls", "go", "go install golang.org/x/tools/gopls@latest", "https://go.dev/gopls/"),
])
def test_a_command_is_given_only_when_its_program_is_on_the_machine(
    repo, machine, marker, server, program, command, page
):
    (repo / marker).write_text("")
    text = tool_check(repo)
    assert f"`{server}` is not on PATH. Install page: {page}" in text and command not in text
    machine.install(program)
    text = tool_check(repo)
    assert f"`{server}` is not on PATH. `{command}`" in text and page not in text


def test_git_cliff_comes_with_a_command_that_works_beside_a_managed_python(repo, machine):
    git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "--allow-empty", "-m", "x", cwd=repo)
    git("tag", "v1", cwd=repo)
    machine.install("pip")
    text = tool_check(repo)
    assert "Install page: https://git-cliff.org/docs/installation/" in text and "pip install" not in text
    for program, command in (
        ("npm", "npm install -g git-cliff"), ("brew", "brew install git-cliff"),
        ("pipx", "pipx install git-cliff"), ("uv", "uv tool install git-cliff"),
    ):
        machine.install(program)
        text = tool_check(repo)
        assert f"is on PATH. `{command}`" in text and "Install page" not in text


@pytest.fixture
def go_server(machine):
    """Puts gopls into a folder that is not on PATH."""
    def put(folder: Path) -> Path:
        folder.mkdir(parents=True)
        (folder / "gopls").write_text("#!/bin/sh\n")
        (folder / "gopls").chmod(0o755)
        return folder
    return put


@pytest.mark.parametrize("variables, folder", [
    ({}, "user/go/bin"),
    ({"GOPATH": "{tmp}/first:{tmp}/second"}, "first/bin"),
    ({"GOPATH": "{tmp}/first", "GOBIN": "{tmp}/own"}, "own"),
])
def test_a_go_server_outside_path_gets_the_advice_to_add_its_folder(
    repo, machine, go_server, tmp_path, monkeypatch, variables, folder
):
    for name in ("GOPATH", "GOBIN"):
        monkeypatch.delenv(name, raising=False)
    for name, value in variables.items():
        monkeypatch.setenv(name, value.format(tmp=tmp_path))
    (repo / "go.mod").write_text("")
    where = go_server(tmp_path / folder)
    for program in (None, "go"):  # a go that says nothing leaves the variables counting
        if program:
            machine.install(program)
        text = tool_check(repo)
        assert f"- Go: `gopls` is in `{where}`, which is not on PATH. Add that folder to `PATH`." in text
        assert "go install" not in text


def test_go_is_asked_for_its_folder_where_no_module_can_make_it_download(
    repo, machine, go_server, tmp_path, monkeypatch
):
    # `go env` in a module whose go.mod names a newer Go downloads that Go first (1.27.5).
    monkeypatch.delenv("GOBIN", raising=False)
    (repo / "go.mod").write_text("module x\n\ngo 1.99.0\n")
    where = go_server(tmp_path / "set-with-go-env")
    machine.install("go")
    (tmp_path / "bin" / "go").write_text(
        f'#!/bin/sh\necho "$PWD|$*|$GOTOOLCHAIN" > {tmp_path}/asked\necho {where}\necho {tmp_path}/go\n'
    )
    assert f"`gopls` is in `{where}`" in tool_check(repo)
    assert (tmp_path / "asked").read_text().strip() == "/|env GOBIN GOPATH|local"


def test_a_go_that_does_not_answer_in_time_leaves_open_whether_its_server_is_there(repo, machine):
    (repo / "go.mod").write_text("")
    machine.install("go")
    Path(shutil.which("go")).write_text(f"#!/bin/sh\nexec {shutil.which('sleep', path=REAL_PATH)} 30\n")
    text = says(repo)
    assert "Not checked, because go took too long: whether `gopls` is installed here." in text
    assert "`gopls` is not on PATH" not in text
    assert "`gopls-lsp` plugin is not enabled" in text  # what was checked is still said


def test_the_start_folders_own_language_is_checked(repo, machine):
    deep = repo / "services" / "billing" / "api"
    deep.mkdir(parents=True)
    (deep / "go.mod").write_text("")
    (deep / "client").mkdir()
    assert tool_check(repo) == ""
    assert "- Go: " in tool_check(deep)


def test_the_language_of_a_start_folder_outside_a_repo_is_checked(machine, tmp_path):
    plain = tmp_path / "plain"
    (plain / "pkg").mkdir(parents=True)
    (plain / "go.mod").write_text("")
    assert "- Go: " in tool_check(plain)
    assert tool_check(plain / "pkg") == ""
