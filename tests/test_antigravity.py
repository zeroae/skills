"""Check Antigravity plugin manifests, validation, installation, and hooks."""
from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest

from conftest import REPO, git

PLUGINS_DIR = REPO / "plugins"
KNOWN_MULTI_TOOL_WARNINGS = {"hooks/hooks.json"}


def plugin_dirs() -> list[Path]:
    return sorted(p for p in PLUGINS_DIR.iterdir() if p.is_dir())


def test_every_plugin_has_matching_antigravity_manifest():
    marketplace = {
        p["name"]: p
        for p in json.loads((REPO / ".claude-plugin" / "marketplace.json").read_text())["plugins"]
    }
    for plugin in plugin_dirs():
        claude_manifest = json.loads((plugin / ".claude-plugin" / "plugin.json").read_text())
        agy_path = plugin / ".antigravity-plugin" / "plugin.json"
        assert agy_path.is_file(), f"missing {agy_path}"
        agy_manifest = json.loads(agy_path.read_text())

        assert agy_manifest["$schema"] == "https://antigravity.google/schemas/v1/plugin.json"
        for field in ("name", "version", "description"):
            assert agy_manifest.get(field) == claude_manifest.get(field), f"{plugin.name}: {field} mismatch"
        assert agy_manifest["version"] == marketplace[plugin.name]["version"]


def test_zae_root_hooks_json_executes_from_plugin_root(tmp_path: Path):
    zae = PLUGINS_DIR / "zae"
    hooks_cfg = json.loads((zae / "hooks.json").read_text())
    handlers = hooks_cfg["zae-session-start"]["SessionStart"]
    assert isinstance(handlers, list) and len(handlers) == 1
    cmd = handlers[0]["command"]
    assert "CLAUDE_PLUGIN_ROOT" not in cmd

    repo = tmp_path / "workspace"
    repo.mkdir()
    git("init", "-q", cwd=repo)
    ours = repo / "docs" / "agents" / "issue-tracker.md"
    ours.parent.mkdir(parents=True)
    ours.write_text("# Issue tracker: Linear\n")

    payload = {
        "conversationId": "conv-1",
        "workspacePaths": [str(repo)],
        "cwd": str(repo),
        "hookEventName": "SessionStart",
    }
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_PLUGIN_ROOT", "PLUGIN_ROOT")}
    env["PLUGIN_ROOT"] = str(zae)
    run = subprocess.run(
        shlex.split(cmd),
        cwd=zae,
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        check=True,
        env=env,
        timeout=30,
    )
    out = json.loads(run.stdout)
    text = out["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert str(ours) in text
    assert "- `implement` (u):" in text


@pytest.mark.skipif(not shutil.which("agy"), reason="requires the Antigravity CLI")
def test_agy_validates_every_plugin():
    for plugin in plugin_dirs():
        run = subprocess.run(
            ["agy", "plugin", "validate", "--json", str(plugin)],
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert run.returncode == 0, f"{plugin.name}: {run.stdout}\n{run.stderr}"
        report = json.loads(run.stdout)
        unexpected = [
            f
            for f in report.get("findings", [])
            if f.get("severity") == "error"
            or (f.get("severity") == "warning" and f.get("file") not in KNOWN_MULTI_TOOL_WARNINGS)
        ]
        assert unexpected == [], f"{plugin.name}: unexpected findings: {unexpected}"


@pytest.mark.skipif(not shutil.which("agy"), reason="requires the Antigravity CLI")
def test_agy_installs_all_plugins_natively(tmp_path: Path):
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    env = {**os.environ, "HOME": str(fake_home)}

    for plugin in plugin_dirs():
        subprocess.run(
            ["agy", "plugin", "install", str(plugin)],
            cwd=tmp_path,
            env=env,
            capture_output=True,
            text=True,
            check=True,
            timeout=30,
        )

    listed = json.loads(
        subprocess.check_output(["agy", "plugin", "list", "--json"], cwd=tmp_path, env=env, text=True, timeout=30)
    )
    by_name = {item["name"]: item for item in listed}
    assert set(by_name) == {p.name for p in plugin_dirs()}

    for plugin in plugin_dirs():
        entry = by_name[plugin.name]
        assert entry["enabled"] is True
        assert entry["source"] == "antigravity"
        expected_skills = sorted(p.parent.name for p in (plugin / "skills").glob("*/SKILL.md"))
        assert sorted(entry.get("skills", [])) == expected_skills

    assert by_name["zae"].get("hooks") == ["zae-session-start"]
    assert by_name["cspy"].get("agents") == ["architecture-auditor"]
    assert by_name["dynamodb"].get("agents") == ["auditor"]
