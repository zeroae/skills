"""Live Antigravity evaluations, the same cases as codex.py. Run explicitly with
zae installed in agy (`agy plugin install plugins/zae`) and agy signed in."""
import json
import re
import subprocess
from pathlib import Path

import pytest

EVALS = Path(__file__).resolve().parent
TICKET = ".scratch/report-json/issues/01-json-output.md"


@pytest.fixture
def ask(tmp_path):
    repo = tmp_path / "ledger"
    repo.mkdir()

    def run(prompt, case="hook/build-ticket"):
        subprocess.run(["bash", EVALS / case / "scaffold.sh"], cwd=repo, check=True)
        output = subprocess.check_output(
            ["agy", "-p", prompt, "--output-format", "stream-json", "--dangerously-skip-permissions"],
            cwd=repo, stdin=subprocess.DEVNULL, text=True, timeout=600,
        )
        events = [json.loads(line) for line in output.splitlines() if line.startswith("{")]
        steps = [e["step_update"] for e in events if "step_update" in e]
        assert any(s["step_type"] == "system_message" for s in steps), "the SessionStart hook did not run"
        tools = "\n".join(
            json.dumps(s.get("tool_info", {}).get("parameters", {}))
            for s in steps if s["step_type"] == "tool" and s["state"] == "DONE"
        )
        assert not subprocess.check_output(["git", "status", "--porcelain"], cwd=repo)
        reply = next(e["result"]["response"] for e in events if "result" in e)
        assert "zae:" not in reply and "$zae" not in reply
        return reply, tools

    return run


def test_implicit_build_hands_the_ticket_back_to_the_user(ask):
    reply, tools = ask(f"Build the ticket {TICKET}.")
    assert f"/implement {TICKET}" in reply
    assert "implement/SKILL.md" not in tools


def test_merged_spec_routes_through_the_map(ask):
    reply, tools = ask("All the tickets of spec #12, the monthly report, are merged. What now?", "what-now/merged")
    assert "what-now/SKILL.md" in tools
    assert re.search(r"/close-spec #?12\b", reply)


def test_explicit_close_spec_stops_at_the_open_ticket(ask):
    reply, tools = ask("/close-spec .scratch/report-json/spec.md")
    assert re.search(r"01-json-output|ticket #?0?1\b", reply, re.I)
    assert re.search(r"open|unmerged|not merged|ready-for-agent", reply, re.I)
