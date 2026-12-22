"""Check the actual Codex skill list without a login or a model request."""
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from conftest import REPO


@pytest.mark.skipif(not shutil.which("codex"), reason="requires the Codex CLI")
def test_codex_installs_zae_and_keeps_user_only_skills_out_of_the_prompt(tmp_path):
    home = tmp_path / "codex"
    home.mkdir()

    def codex(*args):
        return subprocess.check_output(
            ["codex", *args], cwd=tmp_path, env={**os.environ, "CODEX_HOME": str(home)}, text=True,
        )

    codex("plugin", "marketplace", "add", str(REPO))
    installed = json.loads(codex("plugin", "add", "zae@zeroae", "--json"))
    cached = Path(installed["installedPath"]) / "skills"
    skills = (REPO / "plugins/zae/skills").glob("*/SKILL.md")
    expected = set()
    for skill in skills:
        assert (cached / skill.parent.name / "SKILL.md").is_file()
        if "disable-model-invocation: true" not in skill.read_text().split("---", 2)[1]:
            expected.add(skill.parent.name)
    prompt = codex("debug", "prompt-input")
    assert set(re.findall(r"zae:([a-z0-9-]+)", prompt)) == expected


@pytest.mark.skipif(not shutil.which("codex"), reason="requires the Codex CLI")
def test_codex_installs_antt_and_offers_its_skill(tmp_path):
    home = tmp_path / "codex"
    home.mkdir()

    def codex(*args):
        return subprocess.check_output(
            ["codex", *args], cwd=tmp_path, env={**os.environ, "CODEX_HOME": str(home)}, text=True,
        )

    codex("plugin", "marketplace", "add", str(REPO))
    installed = json.loads(codex("plugin", "add", "antt@zeroae", "--json"))
    assert (Path(installed["installedPath"]) / "skills/antt/SKILL.md").is_file()
    assert "antt:antt" in codex("debug", "prompt-input")


@pytest.mark.skipif(not shutil.which("codex"), reason="requires the Codex CLI")
def test_codex_loads_antt_mcp_server(tmp_path):
    home = tmp_path / "codex"
    home.mkdir()

    def codex(*args):
        return subprocess.check_output(
            ["codex", *args], cwd=tmp_path, env={**os.environ, "CODEX_HOME": str(home)}, text=True,
        )

    codex("plugin", "marketplace", "add", str(REPO))
    codex("plugin", "add", "antt@zeroae")
    servers = {m["name"]: m for m in json.loads(codex("mcp", "list", "--json"))}
    assert "antt" in servers
    assert servers["antt"]["enabled"] is True
    assert servers["antt"]["transport"]["command"] == "npx"
    assert servers["antt"]["transport"]["args"] == ["-y", "@zeroae/antt", "mcp"]
