"""Check the antt plugin's MCP server configuration for Antigravity and Codex (and Claude Code isolation)."""
from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from conftest import REPO

ANTT = REPO / "plugins" / "antt"


def test_antt_codex_manifest_matches_claude_and_declares_mcp_config():
    claude = json.loads((ANTT / ".claude-plugin" / "plugin.json").read_text())
    codex_path = ANTT / ".codex-plugin" / "plugin.json"
    assert codex_path.is_file()
    codex = json.loads(codex_path.read_text())
    for field in ("name", "version", "description"):
        assert codex.get(field) == claude.get(field), f"antt: {field} mismatch"
    assert codex.get("skills") == "./skills/"
    assert codex.get("mcpServers") == "./mcp_config.json"


def test_antt_mcp_config_runs_zeroae_antt_mcp():
    cfg = json.loads((ANTT / "mcp_config.json").read_text())
    assert cfg == {
        "mcpServers": {
            "antt": {
                "command": "npx",
                "args": ["-y", "@zeroae/antt", "mcp"],
            }
        }
    }


@pytest.mark.skipif(not shutil.which("claude"), reason="requires the Claude Code CLI")
def test_claude_code_keeps_lsp_and_does_not_load_antt_mcp():
    run = subprocess.run(
        ["claude", "plugin", "validate", str(ANTT)],
        capture_output=True, text=True, check=True, timeout=30,
    )
    assert "mcpServers" not in run.stdout
    assert "@zeroae/antt" not in run.stdout
    assert (ANTT / ".lsp.json").is_file()
