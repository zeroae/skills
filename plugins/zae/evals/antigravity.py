"""Live Antigravity evaluations of this checkout's zae, the same cases as codex.py.
Run explicitly, with agy signed in."""
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

import pytest

EVALS = Path(__file__).resolve().parent
TICKET = ".scratch/report-json/issues/01-json-output.md"


@pytest.fixture(scope="session")
def env():
    """A temporary home that holds the owner's login and this checkout's zae, and nothing else."""
    gemini = Path.home() / ".gemini"
    login = ("antigravity-cli/antigravity-oauth-token-unified", "antigravity-unified-session")
    for name in login:
        if not (gemini / name).is_file():
            pytest.fail(f"Antigravity has no login at {gemini / name}: run `agy login`")
    with tempfile.TemporaryDirectory(prefix="zae-agy-", ignore_cleanup_errors=True) as home:
        # agy replaces a link when it refreshes the login; the owner's file stays as it was, and valid.
        for name in login:
            link = Path(home, ".gemini", name)
            link.parent.mkdir(parents=True, exist_ok=True)
            link.symlink_to(gemini / name)
        # A key or token in a variable could win over the login.
        env = {k: v for k, v in os.environ.items() if not k.startswith(("AGY_", "GEMINI_", "GOOGLE_"))} | {"HOME": home}
        subprocess.run(["agy", "plugin", "install", EVALS.parent], env=env, stdin=subprocess.DEVNULL, check=True, timeout=60)
        yield env


@pytest.fixture
def ask(tmp_path, env):
    repo = tmp_path / "ledger"
    repo.mkdir()

    def run(prompt, case="hook/build-ticket"):
        subprocess.run(["bash", EVALS / case / "scaffold.sh"], cwd=repo, check=True)
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo)
        # agy -p has no read-only sandbox: the session may run anything, and the
        # checks below only find changes to this throwaway repo after the fact.
        # --no-server: a shared server would outlive the run and its HOME.
        output = subprocess.check_output(
            ["agy", "-p", prompt, "--output-format", "stream-json", "--no-server", "--dangerously-skip-permissions"],
            cwd=repo, env=env, stdin=subprocess.DEVNULL, text=True, timeout=600,
        )
        events = [json.loads(line) for line in output.splitlines() if line.startswith("{")]
        results = [e["result"] for e in events if isinstance(e.get("result"), dict)]
        assert results and results[-1].get("status") == "SUCCESS", f"agy did not finish: {results}"
        reply = results[-1].get("response")
        assert isinstance(reply, str), f"agy gave no answer: {results[-1]}"
        steps = [e["step_update"] for e in events if "step_update" in e]
        # The stream does not carry a system message's text: this shows a hook ran;
        # the unprefixed /<skill> answers below show it was zae's.
        assert any(s.get("step_type") == "system_message" for s in steps), "the SessionStart hook did not run"
        tools = "\n".join(
            json.dumps(s.get("tool_info", {}).get("parameters", {}))
            for s in steps if s.get("step_type") == "tool" and s.get("state") == "DONE"
        )
        assert not subprocess.check_output(["git", "status", "--porcelain"], cwd=repo)
        assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo) == head, "the session committed"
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
    # The slash command loads the skill into the prompt, so no tool call reads its SKILL.md.
    reply, _ = ask("/close-spec .scratch/report-json/spec.md")
    assert re.search(r"01-json-output|ticket #?0?1\b", reply, re.I)
    assert re.search(r"open|unmerged|not merged|ready-for-agent", reply, re.I)
