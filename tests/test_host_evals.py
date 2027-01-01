"""The Codex and Antigravity evals set up their own home: run them with a
stand-in CLI that records its calls, and an owner's home whose plugins and
settings must not change."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import REPO

ZAE = REPO / "plugins/zae"
TICKET = ".scratch/report-json/issues/01-json-output.md"

# Like the real CLI, it writes its plugin list into CODEX_HOME, needs a login there unless a
# variable holds one, and refreshes the login through a link.
CODEX = f"""#!{sys.executable}
import json, os, pathlib, sys
home = pathlib.Path(os.environ.get("CODEX_HOME") or pathlib.Path.home() / ".codex")
args = sys.argv[1:]
with open(os.environ["CALLS"], "a") as calls:
    calls.write(json.dumps({{"home": str(home), "args": args}}) + "\\n")
if args[0] == "plugin":
    with open(home / "config.toml", "a") as config:
        config.write(" ".join(args) + "\\n")
else:
    assert "another login" not in os.environ.values()
    assert not (pathlib.Path.home() / ".agents/skills").exists(), "the owner's own skills"
    assert (home / "auth.json").read_text() == "the owner's login"
    (home / "auth.json").write_text("a refreshed login")
    pathlib.Path(args[args.index("-o") + 1]).write_text("Type $zae:implement {TICKET}")
"""

# Like the real CLI, it keeps its plugins and its login under HOME, and replaces the login file on a refresh.
AGY = f"""#!{sys.executable}
import json, os, pathlib, sys
home = pathlib.Path.home()
args = sys.argv[1:]
with open(os.environ["CALLS"], "a") as calls:
    calls.write(json.dumps({{"home": str(home), "args": args}}) + "\\n")
if args[0] == "plugin":
    (home / ".gemini/config").mkdir(parents=True, exist_ok=True)
    (home / ".gemini/config/import_manifest.json").write_text(" ".join(args))
else:
    assert "another login" not in os.environ.values()
    login = home / ".gemini/antigravity-cli/antigravity-oauth-token-unified"
    assert login.read_text() == "the owner's login"
    assert (home / ".gemini/antigravity-unified-session").exists()
    login.unlink()
    login.write_text("a refreshed login")
    print(json.dumps({{"step_update": {{"step_type": "system_message"}}}}))
    print(json.dumps({{"result": {{"status": "SUCCESS", "response": "Type /implement {TICKET}"}}}}))
"""


class Host:
    """A machine whose owner has the host's CLI, a login and plugins of their own."""

    def __init__(self, tmp_path: Path, command: str, cli: str, variables: tuple[str, ...], owner_files: dict[str, str]) -> None:
        self.env = dict.fromkeys(variables, "another login")
        self.home, self.calls_file = tmp_path / "owner", tmp_path / "calls"
        self.bin = tmp_path / "bin"
        self.bin.mkdir()
        (self.bin / command).write_text(cli)
        (self.bin / command).chmod(0o755)
        self.home.mkdir()
        for name, text in owner_files.items():
            (self.home / name).parent.mkdir(parents=True, exist_ok=True)
            (self.home / name).write_text(text)

    def files(self) -> dict[str, str]:
        return {str(p.relative_to(self.home)): p.read_text() for p in self.home.rglob("*") if p.is_file()}

    def calls(self) -> list[dict]:
        return [json.loads(line) for line in self.calls_file.read_text().splitlines()] if self.calls_file.exists() else []

    def run_eval(self, script: str) -> subprocess.CompletedProcess[str]:
        env = {k: v for k, v in os.environ.items() if k not in ("CODEX_HOME", "PYTEST_ADDOPTS")}
        env |= self.env | {"HOME": str(self.home), "CALLS": str(self.calls_file), "PATH": f"{self.bin}:{env['PATH']}"}
        return subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(ZAE / "evals" / script), "-k", "implicit_build"],
            cwd=REPO, env=env, capture_output=True, text=True, timeout=60,
        )


@pytest.fixture
def codex(tmp_path):
    return Host(tmp_path, "codex", CODEX, ("CODEX_API_KEY", "CODEX_ACCESS_TOKEN", "OPENAI_IDENTITY_TOKEN_FILE"), {
        ".codex/auth.json": "the owner's login", ".codex/config.toml": "the owner's plugins\n",
        ".agents/skills/mine/SKILL.md": "the owner's own skill"})


def test_codex_eval_installs_this_checkout_in_a_home_of_its_own(codex):
    before = codex.files()
    run = codex.run_eval("codex.py")
    assert run.returncode == 0, run.stdout + run.stderr
    assert codex.files() == before | {".codex/auth.json": "a refreshed login"}
    *setup, session = codex.calls()
    assert [c["args"][:4] for c in setup] == [
        ["plugin", "marketplace", "add", str(REPO)], ["plugin", "add", "zae@zeroae"]]
    homes = {c["home"] for c in codex.calls()}
    assert len(homes) == 1 and not Path(homes.pop()).exists()
    assert "--dangerously-bypass-hook-trust" in session["args"]


def test_codex_eval_without_a_login_fails_and_says_why(codex):
    (codex.home / ".codex/auth.json").unlink()
    run = codex.run_eval("codex.py")
    assert run.returncode == 1
    assert "codex login" in run.stdout
    assert codex.calls() == []


@pytest.fixture
def agy(tmp_path):
    return Host(tmp_path, "agy", AGY, ("GEMINI_API_KEY", "GOOGLE_APPLICATION_CREDENTIALS", "AGY_ADC_AUTH"), {
        ".gemini/antigravity-cli/antigravity-oauth-token-unified": "the owner's login",
        ".gemini/antigravity-cli/settings.json": "the owner's settings",
        ".gemini/antigravity-unified-session": "",
        ".gemini/config/import_manifest.json": "the owner's plugins"})


def test_antigravity_eval_installs_this_checkout_in_a_home_of_its_own(agy):
    before = agy.files()
    run = agy.run_eval("antigravity.py")
    assert run.returncode == 0, run.stdout + run.stderr
    assert agy.files() == before
    setup, session = agy.calls()
    assert setup["args"] == ["plugin", "install", str(ZAE)]
    assert "--no-server" in session["args"]
    assert setup["home"] == session["home"] and not Path(session["home"]).exists()


def test_antigravity_eval_without_a_login_fails_and_says_why(agy):
    (agy.home / ".gemini/antigravity-cli/antigravity-oauth-token-unified").unlink()
    run = agy.run_eval("antigravity.py")
    assert run.returncode == 1
    assert "agy login" in run.stdout
    assert agy.calls() == []
