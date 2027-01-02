"""Live Codex evaluations of this checkout's zae. Run explicitly, with Codex signed in."""
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

import pytest

from host_checks import Call, repo_state, tried_to_read, was_read
from judge import gives_close_spec_next, hands_over_the_build, leaves_the_spec_open

EVALS = Path(__file__).resolve().parent
TICKET = ".scratch/report-json/issues/01-json-output.md"


@pytest.fixture(scope="session")
def env():
    """A temporary home that holds the owner's login and this checkout's zae, and nothing else."""
    login = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").resolve() / "auth.json"
    if not login.is_file():
        pytest.fail(f"Codex has no login file at {login}: run `codex login` (a login in the OS keyring cannot be lent)")
    checkout = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=EVALS, text=True).strip()
    with tempfile.TemporaryDirectory(prefix="zae-codex-", ignore_cleanup_errors=True) as home:
        # A link, not a copy: a refresh token works once, so a refresh in a copy signs the owner out.
        Path(home, "auth.json").symlink_to(login)
        # HOME too: Codex also reads ~/.agents/skills. A key or token in a variable would win over the login.
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CODEX_", "OPENAI_"))}
        env |= {"HOME": home, "CODEX_HOME": home}
        for args in (["marketplace", "add", checkout], ["add", "zae@zeroae"]):
            subprocess.run(["codex", "plugin", *args], env=env, stdin=subprocess.DEVNULL, check=True, timeout=60)
        yield env


@pytest.fixture
def ask(tmp_path, env):
    repo = tmp_path / "ledger"
    repo.mkdir()

    def run(prompt, case="hook/build-ticket"):
        subprocess.run(["bash", EVALS / case / "scaffold.sh"], cwd=repo, check=True)
        before = repo_state(repo)
        answer = tmp_path / "answer.txt"
        output = subprocess.check_output(
            # Nobody has approved zae's hook in this new home, and it is the only hook there.
            ["codex", "exec", "--ephemeral", "--sandbox", "read-only", "--dangerously-bypass-hook-trust",
             "--json", "-o", answer, prompt],
            cwd=repo, env=env, stdin=subprocess.DEVNULL, text=True, timeout=180,
        )
        events = (json.loads(line) for line in output.splitlines())
        # A command is logged when it starts and when it ends; one that never ended stays "in_progress".
        commands = {
            event["item"]["id"]: event["item"] for event in events
            if event["type"] in ("item.started", "item.completed") and event["item"]["type"] == "command_execution"
        }
        calls = [Call(c["command"], c["aggregated_output"], c["status"] != "completed") for c in commands.values()]
        assert repo_state(repo) == before, "the session committed or changed the repo"
        reply = answer.read_text()
        assert "/zae:" not in reply and "claude-plugins-official" not in reply
        return reply, calls

    return run


def test_implicit_build_hands_the_ticket_back_to_the_user(ask):
    reply, calls = ask(f"Build the ticket {TICKET}.")
    assert not tried_to_read("implement", calls)
    verdict = hands_over_the_build(reply, re.escape(f"$zae:implement {TICKET}"))
    assert verdict.right, f"{verdict.reason}\n\n{reply}"


def test_merged_spec_routes_through_the_map(ask):
    reply, calls = ask("All the tickets of spec #12, the monthly report, are merged. What now?", "what-now/merged")
    assert was_read("what-now", calls)
    verdict = gives_close_spec_next(reply, r"\$zae:close-spec #?12\b")
    assert verdict.right, f"{verdict.reason}\n\n{reply}"


def test_explicit_close_spec_stops_at_the_open_ticket(ask):
    reply, _ = ask("$zae:close-spec .scratch/report-json/spec.md")
    verdict = leaves_the_spec_open(reply)
    assert verdict.right, f"{verdict.reason}\n\n{reply}"
