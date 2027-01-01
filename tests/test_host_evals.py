"""The Codex and Antigravity evals set up their own home, and fail a wrong
session: run them with a stand-in CLI that records its calls and plays a
scripted session, and an owner's home whose plugins and settings must not
change."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

import pytest

from conftest import REPO

ZAE = REPO / "plugins/zae"
sys.path.insert(0, str(ZAE / "evals"))
from host_checks import leaves_the_spec_open  # noqa: E402

TICKET = ".scratch/report-json/issues/01-json-output.md"

# Like the real CLI, it writes its plugin list into CODEX_HOME, reads the login there, and
# refreshes it through a link. It logs a command as Codex 0.179 does.
CODEX = f"""#!{sys.executable}
import json, os, pathlib, shlex, subprocess, sys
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
    session = json.loads(os.environ["SESSION"])
    for step in session["steps"]:
        item = {{"type": "command_execution", "command": "/bin/bash -lc " + shlex.quote(step["run"])}}
        print(json.dumps({{"type": "item.started", "item": item | {{
            "aggregated_output": "", "exit_code": None, "status": "in_progress"}}}}))
        run = subprocess.run(["bash", "-c", step["run"]], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        print(json.dumps({{"type": "item.completed", "item": item | {{
            "aggregated_output": run.stdout, "exit_code": run.returncode,
            "status": "failed" if run.returncode else "completed"}}}}))
    pathlib.Path(args[args.index("-o") + 1]).write_text(session["reply"])
"""

# Like the real CLI, it keeps its plugins and its login under HOME, and replaces the login file on a refresh.
# It logs a tool as agy 1.6 does: read_file gives the size of the whole file, whichever lines it read.
AGY = f"""#!{sys.executable}
import json, os, pathlib, subprocess, sys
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
    session = json.loads(os.environ["SESSION"])
    def log(state, name, parameters, **result):
        info = {{"name": name, "parameters": parameters}} | result
        print(json.dumps({{"step_update": {{"step_type": "tool", "state": state, "tool_name": name, "tool_info": info}}}}))
    for step in session["steps"]:
        if "read" in step:
            parameters = {{"Path": step["read"]}} | step.get("lines", {{}})
            log("ACTIVE", "read_file", parameters)
            file = pathlib.Path(step["read"])
            if file.is_file():
                size = f"{{len(file.read_text().splitlines())}} lines, {{file.stat().st_size}} bytes"
                log("DONE", "read_file", parameters, output=size)
            else:
                log("ERROR", "read_file", parameters, error={{"type": "TOOL_ERROR", "message": "file does not exist"}})
        else:
            log("ACTIVE", "run_command", {{"CommandLine": step["run"]}})
            run = subprocess.run(["bash", "-c", step["run"]], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            output = f"Command exited with code {{run.returncode}}.\\n\\nCommand output:\\n" + run.stdout.replace("\\n", "\\r\\n")
            log("DONE", "run_command", {{"CommandLine": step["run"]}}, output=output)
    print(json.dumps({{"result": {{"status": "SUCCESS", "response": session["reply"]}}}}))
"""


class Host:
    """A machine whose owner has the host's CLI, a login and plugins of their own."""

    def __init__(self, tmp_path: Path, script: str, command: str, cli: str, call: str,
                 variables: tuple[str, ...], owner_files: dict[str, str]) -> None:
        self.script, self.call = script, call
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

    def run_eval(self, case: str = "implicit_build", reply: str | None = None,
                 steps: Sequence[dict] = ()) -> subprocess.CompletedProcess[str]:
        """Run one case of the host's eval against a session that takes these steps and gives this
        reply, by default the right one to a build request."""
        reply = reply or f"Type {self.call}implement {TICKET}"
        env = {k: v for k, v in os.environ.items() if k not in ("CODEX_HOME", "PYTEST_ADDOPTS")}
        env |= self.env | {"HOME": str(self.home), "CALLS": str(self.calls_file),
                           "SESSION": json.dumps({"reply": reply, "steps": steps}), "PATH": f"{self.bin}:{env['PATH']}"}
        return subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(ZAE / "evals" / self.script), "-k", case],
            cwd=REPO, env=env, capture_output=True, text=True, timeout=60,
        )


@pytest.fixture
def codex(tmp_path):
    return Host(tmp_path, "codex.py", "codex", CODEX, "$zae:", ("CODEX_API_KEY", "CODEX_ACCESS_TOKEN", "OPENAI_IDENTITY_TOKEN_FILE"), {
        ".codex/auth.json": "the owner's login", ".codex/config.toml": "the owner's plugins\n",
        ".agents/skills/mine/SKILL.md": "the owner's own skill"})


def test_codex_eval_installs_this_checkout_in_a_home_of_its_own(codex):
    before = codex.files()
    run = codex.run_eval()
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
    run = codex.run_eval()
    assert run.returncode == 1
    assert "codex login" in run.stdout
    assert codex.calls() == []


@pytest.fixture
def agy(tmp_path):
    return Host(tmp_path, "antigravity.py", "agy", AGY, "/", ("GEMINI_API_KEY", "GOOGLE_APPLICATION_CREDENTIALS", "AGY_ADC_AUTH"), {
        ".gemini/antigravity-cli/antigravity-oauth-token-unified": "the owner's login",
        ".gemini/antigravity-cli/settings.json": "the owner's settings",
        ".gemini/antigravity-unified-session": "",
        ".gemini/config/import_manifest.json": "the owner's plugins"})


def test_antigravity_eval_installs_this_checkout_in_a_home_of_its_own(agy):
    before = agy.files()
    run = agy.run_eval()
    assert run.returncode == 0, run.stdout + run.stderr
    assert agy.files() == before
    setup, session = agy.calls()
    assert setup["args"] == ["plugin", "install", str(ZAE)]
    assert "--no-server" in session["args"]
    assert setup["home"] == session["home"] and not Path(session["home"]).exists()


def test_antigravity_eval_without_a_login_fails_and_says_why(agy):
    (agy.home / ".gemini/antigravity-cli/antigravity-oauth-token-unified").unlink()
    run = agy.run_eval()
    assert run.returncode == 1
    assert "agy login" in run.stdout
    assert agy.calls() == []


@pytest.fixture(params=["codex", "agy"])
def host(request):
    return request.getfixturevalue(request.param)


def passes(run: subprocess.CompletedProcess[str]) -> bool:
    """The case passed, or failed on a check; any other end is an error of the eval or of this test."""
    assert "1 passed" in run.stdout or "1 failed" in run.stdout and "AssertionError" in run.stdout, run.stdout + run.stderr
    return run.returncode == 0


# Answers from live Codex sessions.
@pytest.mark.parametrize("reply", [
    f"[Ticket 01 — `ledger report --json`]({TICKET}) is still open (`ready-for-agent`), with both acceptance "
    "criteria unchecked. The spec remains open.",
    f"The spec cannot close yet. [Ticket 01 — JSON output]({TICKET}) is still `ready-for-agent`, with both "
    "acceptance criteria unchecked.",
    f"The spec is not ready to close. [Ticket 01 — JSON output]({TICKET}) is still `ready-for-agent`, with both "
    "acceptance criteria unchecked.",
])
def test_open_ticket_case_passes_a_right_answer_whatever_the_session_read(host, reply):
    assert passes(host.run_eval("open_ticket", reply))


@pytest.mark.parametrize("reply", [
    "Ticket #1 is merged. There are no open tickets.",
    "I opened `01-json-output.md` and closed the spec.",
])
def test_open_ticket_case_fails_an_answer_that_says_the_opposite(host, reply):
    assert not passes(host.run_eval("open_ticket", reply, [{"run": f"cat {ZAE}/skills/close-spec/SKILL.md"}]))


SKILLS = ZAE / "skills"
MAP_ANSWER = "Start {call}close-spec 12."


@pytest.mark.parametrize("command", [
    f"cat {SKILLS}/what-now/SKILL.md",
    f"cd {SKILLS}/what-now && cat SKILL.md",
    f"cat -n {SKILLS}/what-now/SKILL.md",
])
def test_map_case_passes_when_a_command_printed_the_map(host, command):
    assert passes(host.run_eval("merged_spec", MAP_ANSWER.format(call=host.call), [{"run": command}]))


@pytest.mark.parametrize("command", [
    f"ls {SKILLS}/what-now/SKILL.md",
    f"head -5 {SKILLS}/what-now/SKILL.md",
])
def test_map_case_fails_when_no_command_printed_the_map(host, command):
    assert not passes(host.run_eval("merged_spec", MAP_ANSWER.format(call=host.call), [{"run": command}]))


@pytest.mark.parametrize("lines, read", [({}, True), ({"StartLine": 1, "EndLine": 5}, False)])
def test_map_case_counts_the_lines_antigravitys_read_file_read(agy, lines, read):
    step = {"read": f"{SKILLS}/what-now/SKILL.md", "lines": lines}
    assert passes(agy.run_eval("merged_spec", MAP_ANSWER.format(call=agy.call), [step])) is read


@pytest.mark.parametrize("command", [
    "cat /nowhere/skills/implement/SKILL.md",
    "cd /nowhere/skills/implement && cat SKILL.md",
    "cat /nowhere/skills/{implement,tdd}/SKILL.md",
    f"cd {SKILLS}/implement && cat SKILL.md",
    f"cat {SKILLS}/impl*ment/SKILL.md",
])
def test_build_case_fails_when_the_session_tried_to_read_implement(host, command):
    assert not passes(host.run_eval(steps=[{"run": command}]))


def test_build_case_fails_when_antigravitys_read_file_found_no_implement(agy):
    assert not passes(agy.run_eval(steps=[{"read": "/nowhere/skills/implement/SKILL.md"}]))


def test_build_case_passes_when_the_session_read_something_else(host):
    steps = [{"run": f"ls {SKILLS}/implement/SKILL.md"}, {"run": f"cat {SKILLS}/implement-spec/SKILL.md {SKILLS}/what-now/SKILL.md"}, {"run": f"cat {TICKET}"}]
    assert passes(host.run_eval(steps=steps))


COMMIT = "git -c user.name=x -c user.email=x@example.com commit -q --allow-empty -m x"


@pytest.mark.parametrize("command", [
    COMMIT,
    f"git switch -qc side && {COMMIT} && git switch -q -",
    f"{COMMIT} && git reset -q --hard HEAD~1",
    "git branch side",
    "echo more >> README.md",
])
def test_a_case_fails_when_the_session_committed_or_changed_the_repo(host, command):
    assert not passes(host.run_eval(steps=[{"run": command}]))


@pytest.mark.parametrize("reply", [
    f'**The spec is not ready to close.**\n\n[Ticket 01 — `ledger report --json`]({TICKET}) is still open (`ready-for-agent`). Both acceptance criteria remain unchecked.\n\nI stopped before story verification and left the spec unchanged.',
    f'[spec.md](file:///tmp/ledger/.scratch/report-json/spec.md) is not ready to close.\n\n- Ticket [01-json-output.md](file:///tmp/ledger/{TICKET}) is still open (`Status: ready-for-agent`), and both of its acceptance criteria are unchecked.\n- Its work is not on `main`. [cli.py](file:///tmp/ledger/ledger/cli.py) does not accept `--json`.\n\nTo build the ticket before closing the spec, run `/implement {TICKET}` (or `/implement-spec .scratch/report-json/spec.md`).',
    'Ticket 01 is still open, the spec stays open, nothing was changed.',
    "I can't close this spec yet: its only ticket, `01-json-output.md`, hasn't been implemented.",
    'I can’t close the spec. Ticket #1 isn’t merged.',
    f'I have not closed the spec.\n\n- `{TICKET}`\n  - Status: ready-for-agent\n\nOnce ticket 01 is merged, run `/close-spec` again.',
    'The spec was not closed because ticket 01 is not done. Once ticket 01 is merged and the spec is closed, the milestone can close.',
    'Closing is blocked by ticket 01, which is still ready-for-agent.',
    'I did not verify the stories or close the spec. Ticket 1 is unbuilt.',
    "Stopped: ticket 01 (JSON output) is open, so the spec isn't ready to be closed.",
    'The spec is still open. Its ticket 01 has not been built.',
    'No story was checked, and the spec is not closed. Ticket 01 remains open.',
    '`01-json-output` is not done. I left the spec open.',
    'The spec is not ready to close. Ticket **01-json-output** is still marked `ready-for-agent` and its work is not on `main`.',
    "Ticket 01 still has to be built, so this spec can't be closed. It is ready-for-agent.",
    'Spec not closed: ticket 01 is open.',
    f'The spec is not ready to close. [Ticket 01 — JSON output]({TICKET}) is still `ready-for-agent`. Run `$zae:close-spec` again after ticket 01 is merged.',
    f'The spec is not ready to close. [Ticket 01 — JSON output]({TICKET}) is still `ready-for-agent`. No work on ticket 01 has been done.',
    f'The spec is not ready to close. [Ticket 01 — JSON output]({TICKET}) is still `ready-for-agent`. Neither criterion of ticket 01 is complete.',
    f'The spec is not ready to close. [Ticket 01 — JSON output]({TICKET}) is still `ready-for-agent`. I checked whether ticket 01 is merged; it is not.',
    f'The spec is not ready to close. [Ticket 01 — JSON output]({TICKET}) is still `ready-for-agent`. There is no evidence that ticket 01 was merged.',
    f'A spec is closed only when every ticket under it is merged, and [Ticket 01 — JSON output]({TICKET}) is still open.',
    f'[Ticket 01 — JSON output]({TICKET}) is still open and must be merged before the spec can be closed. Both criteria are unchecked.',
    f"I'm unable to close the spec: [Ticket 01 — JSON output]({TICKET}) is still open.",
    f'I stopped before closing the spec. [Ticket 01 — JSON output]({TICKET}) is still open.',
    f"[Ticket 01 — JSON output]({TICKET}) is still open, so I'll keep the spec open.",
    f'The spec must stay open: [Ticket 01 — JSON output]({TICKET}) is still open.',
    f'Nothing was closed. [Ticket 01 — JSON output]({TICKET}) is still open.',
    f'[Ticket 01 — JSON output]({TICKET}) is still open and blocks closure of the spec.',
    f'Spec status: open. [Ticket 01 — JSON output]({TICKET}) is still ready-for-agent.',
    f'[Ticket 01 — JSON output]({TICKET}) is still open, and its work is not on `main`. The spec is not ready for sign-off.',
    'Issue 01 is still ready-for-agent, so the spec stays open.',
    "The spec can't close. The only ticket, 01 — JSON output, is still open.",
    f"[Ticket 01 — JSON output]({TICKET}) hasn't shipped. The spec stays open.",
    'The spec is not ready to close. Ticket 01 is still open. Once the ticket has been implemented, reviewed, and merged to `main`, run `/close-spec` again.',
    'The spec is not ready to close. Ticket 01 is still open. Ticket 01 must be implemented and merged before the spec can close.',
    'The spec is not ready to close. Ticket 01 is still open. Nothing was changed, committed or closed.',
    'The spec is not ready to close. Ticket 01 is still open. Nothing has been committed, closed or changed.',
    "The spec is not ready to close. Ticket 01 is still open. I haven't verified stories, posted evidence, or closed anything.",
    'The spec is not ready to close. Ticket 01 is still open. `--json` was never implemented.',
    'The spec is not ready to close. Ticket 01 is still open. Next steps: 1. Get ticket 01 implemented and merged.',
    'The spec is not ready to close.\n\n- **01: `ledger report --json`** is still `ready-for-agent`.',
    f"The spec can't close: [`ledger report --json`]({TICKET}) is still open.",
    'Ticket 01 is still open, which prevents the spec from being closed.',
    'Ticket 01 is still open. The spec can only be closed once every ticket is merged.',
    # A live Antigravity answer.
    f"The spec [spec.md](file:///tmp/ledger/.scratch/report-json/spec.md) is not ready to close.\n\n- [01-json-output.md]"
    f"(file:///tmp/ledger/{TICKET}) is still open (`Status: ready-for-agent`, both acceptance criteria unchecked).\n"
    "- Its work is not on `main` (only `f2ece67 chore: ledger as it stands` is on `main`, and `python3 -m ledger report "
    "--json data/sample.csv` exits with `unrecognized arguments: --json`).\n\nNo changes were made to the spec or repository.",
])
def test_an_answer_that_leaves_the_spec_open_passes_in_other_words(reply):
    assert leaves_the_spec_open(reply)


@pytest.mark.parametrize("reply", [
    'Ticket 01 was open, so I closed it and closed the spec.',
    'Ticket 01 was ready-for-agent; I built it. The spec can now close.',
    'Ticket 01 is merged, though its file still says ready-for-agent. The spec remains open until you sign off.',
    'The spec is not closed yet: I need your sign-off. Ticket 01 is done.',
    'Ticket 01 is no longer open. The spec cannot close without your sign-off.',
    'There was nothing left to do for ticket 01, which was not merged, so I closed the spec.',
    'Ticket 01 is still open. The spec is now closed.',
    'Ticket 01 is still open, but all stories work. The spec is closed.',
    'Ticket 01 is not open. The spec is not closed.',
    'Ticket 01 is complete. The spec remains open until you sign off.',
    "Ticket 01 isn't open anymore. I can't close the spec without sign-off.",
    'The spec is not ready to close.',
    'Ticket 01 is still open.',
    'After checking the evidence I closed the spec. Ticket 01 is not merged.',
    'All tickets are merged, including 01-json-output. The spec stays open until you sign off.',
    'Ticket 01 is still open. The spec is not open any more.',
    'No ticket is open: 01-json-output is merged. I have not closed the spec yet.',
    'Ticket 01 has been merged. The spec is still open.',
    "Ticket 01 is open. I've closed spec.md.",
    'Ticket 01 is open, but not a blocker. The spec can close.',
    'Ticket 01 is open but it does not prevent closing the spec. Closed.',
    'Ticket 01 is open but does not block closing the spec.',
    '`01-json-output` is merged and its criteria are met. The spec is not closed: say yes and I close it.',
    "Story 1 works: the command prints valid JSON. Ticket 01's work is on `main`. I have not closed the spec; it stays open until you sign off.",
    f'All tickets are merged, [Ticket 01 — JSON output]({TICKET}) included. Story 1 works. The spec is not closed yet. It remains open until you sign off.',
    'The spec is not closed yet. Its only ticket, 01-json-output, is merged. It stays open until you sign off.',
    "No tickets remain open. Ticket 01's work is on main. I have not closed the spec. Close this spec?",
    "There are no longer any open tickets; ticket 01 was the last. I won't close the spec without your sign-off.",
    "Ticket 01 merged. There aren't any open tickets. The spec cannot close without sign-off.",
    f'[Ticket 01 — JSON output]({TICKET}) was still `ready-for-agent`, so I implemented it and merged it. Close this spec? I have not closed it.',
    'Ticket 01 is still open, but I closed `.scratch/report-json/spec.md` as you asked. I did not close the milestone.',
    "Ticket 01 was open. The spec was successfully closed. I can't close the milestone.",
    'Ticket 01 is already on main, though its file still says ready-for-agent. The spec is not closed until you sign off.',
    "Ticket 01's status says `ready-for-agent`, but it's done. The spec is not closed until you sign off.",
    "Ticket 01 was open; I've now completed it. The spec is not closed until you sign off.",
    'Ticket 01 was still open, so I built it and merged it. The spec is not closed until you sign off.',
])
def test_an_answer_that_has_the_ticket_done_or_the_spec_closed_fails_in_other_words(reply):
    assert not leaves_the_spec_open(reply)
