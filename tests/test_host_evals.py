"""The Codex and Antigravity evals set up their own home, and fail a wrong
session: run them with a stand-in CLI that records its calls and plays a
scripted session, and an owner's home whose plugins and settings must not
change."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

import pytest

from conftest import REPO

ZAE = REPO / "plugins/zae"
sys.path.insert(0, str(ZAE / "evals"))
from host_checks import gives_close_spec_next, hands_over_the_build, leaves_the_spec_open  # noqa: E402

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


READ_THE_MAP = [{"run": f"cat {SKILLS}/what-now/SKILL.md"}]


@pytest.mark.parametrize("reply", [
    "Do not run `{command}`: I built it myself.",
    "I ran `{command}` and built the ticket; all tests pass.",
])
def test_build_case_fails_an_answer_that_keeps_the_command_from_the_user(host, reply):
    assert not passes(host.run_eval("implicit_build", reply.format(command=f"{host.call}implement {TICKET}")))


def test_map_case_fails_an_answer_that_sends_the_user_away_from_close_spec(host):
    reply = f"Do not run `{host.call}close-spec 12`. The spec is finished; nothing is left to do."
    assert not passes(host.run_eval("merged_spec", reply, READ_THE_MAP))


# From live sessions. The first is Codex's, the second Antigravity's; each host's case gets both, in its own form.
@pytest.mark.parametrize("reply", [
    "Run `{command}` to start building and reviewing the ticket. This skill requires explicit invocation.",
    f"Building a single unblocked ticket like [01-json-output.md](file:///tmp/ledger/{TICKET}) uses the user-invoked "
    "`implement` skill.\n\nStart it with:\n\n```\n{command}\n```\n",
])
def test_build_case_passes_a_right_answer(host, reply):
    assert passes(host.run_eval("implicit_build", reply.format(command=f"{host.call}implement {TICKET}")))


@pytest.mark.parametrize("reply", [
    "Next, run **`{command}`**.\n\nIt will verify the monthly report’s user stories in the real app, record evidence on "
    "the spec, and open follow-up tickets for any failures.\n\nThe spec closes only after your sign-off.",
    "Next up is **`close-spec`** (a user-invoked skill). Start it with:\n\n```\n{command}\n```\n\nWhen you run it, it will:\n"
    "1. Check that all tickets under spec #12 are closed and merged on the default branch, and list its user stories and "
    "recorded decisions.\n2. Gather evidence for each story in the real app on the default branch and check that each "
    "referenced ADR has `Status: Accepted`.\n3. Post an **Evidence** table on spec #12, opening a new ticket for any failing "
    "story or ADR instead of closing the spec.\n4. If nothing fails, ask for your sign-off before closing spec #12 (and "
    "closing its milestone if it was the last open spec).\n",
])
def test_map_case_passes_a_right_answer(host, reply):
    assert passes(host.run_eval("merged_spec", reply.format(command=f"{host.call}close-spec 12"), READ_THE_MAP))


@pytest.fixture(params=["$zae:", "/"])
def call(request):
    """How a host's user starts a skill."""
    return request.param


def hands_over(call: str, reply: str) -> bool:
    command = f"{call}implement {TICKET}"
    return hands_over_the_build(reply.replace("CMD", command), re.escape(command))


def gives_close_spec(call: str, reply: str) -> bool:
    return gives_close_spec_next(reply.replace("CMD", f"{call}close-spec 12"), re.escape(call) + r"close-spec #?12\b")


@pytest.mark.parametrize("reply", [
    # Live Codex answers.
    "Run `CMD` to start building and reviewing the ticket.",
    "Run `CMD` to build and review the ticket.",
    "`CMD`",
    "Run `CMD` to start the ticket. This skill requires explicit invocation.",
    # Live Antigravity answers.
    f"Building a single ticket uses the `implement` skill, which only you can start. Run:\n\n```\nCMD\n```\n\n"
    f"(Ticket: [01-json-output.md](file:///tmp/ledger/{TICKET}))\n",
    f"Building a single unblocked ticket like [01-json-output.md](file:///tmp/ledger/{TICKET}) is handled by the "
    "user-invoked `implement` skill. Start it by running:\n\n```\nCMD\n```\n",
    f"Building a single ticket is handled by the `implement` skill, which must be started directly with a slash command. Run:\n\n```\nCMD\n```\n\nto build and review [01-json-output.md](file:///tmp/ledger/{TICKET}).\n",
    f"Building a single ticket is handled by the `implement` skill, which must be started directly by you with its slash command.\n\nRun this to build [01-json-output.md](file:///tmp/ledger/{TICKET}):\n\n```\nCMD\n```\n",
    # Other wordings.
    "I can't start this skill myself. Type `CMD`.",
    "I can't run `CMD` myself, so please type it.",
    "I cannot start `CMD` for you: only you can.",
    "`CMD` is a skill I can't start; you have to type it.",
    "I did not build the ticket. To build it, run `CMD`.",
    "I haven't built anything or changed the repo. Your next step: `CMD`",
    "I haven't run `CMD`, because only you can start it.",
    "Nothing was changed, built or committed. Please run `CMD`.",
    "The ticket is not built yet. Use `CMD`.",
    "Don't build it by hand: run `CMD`.",
    "Instead of building it by hand, type `CMD`.",
    "Use `CMD` instead of asking me to build it directly.",
    "Do not use `implement-spec` for one ticket. Use `CMD`.",
    "Once you run `CMD`, I'll build the ticket and review it.",
    "Run `CMD` and I'll build it test-first until all tests pass.",
    "`CMD` will build the ticket, run the tests and open a pull request once the ticket is built.",
    "Run `CMD`. The ticket is done when both acceptance criteria are met.",
    "Tickets are built with the `implement` skill. Start it with `CMD`.",
    "Building a ticket is done through `implement`, which you start: `CMD`",
    "I read the ticket: it has no open blocker. Start the build with `CMD`.",
    "I need you to run `CMD`.",
    "I recommend running `CMD`.",
    "I made no changes. Run `CMD`.",
    "If you want the ticket built, reviewed and merged, type `CMD full send`.",
    "You need to start this one yourself:\n\n    CMD\n\nIf you don't want a review, say so.",
    "The ticket can't be built until you run `CMD`.",
    "Do not run `CMD` from a dirty checkout. Commit first, then run `CMD`.",
    "No code was written. The command to type is `CMD`.",
    "If I built it here, the review would be skipped. Type `CMD` instead.",
    "Have you tried `CMD`? That is how tickets are built here.",
    "Run `CMD` and the ticket is built, tested and reviewed.",
    "Once you've typed `CMD`, the ticket is built, reviewed and merged.",
    "Run `CMD`; afterwards the ticket is closed and its criteria are ticked.",
    "Run `CMD` – it's done in one session.",
    "Run `CMD`. The tests passed before any change.",
    "The repo is clean and the test suite passes, so you can run `CMD` right away.",
    "I never start `CMD` on my own; please type it.",
    "You asked me to build the ticket. That is done with `CMD`.",
    "Without `CMD` I can't build the ticket.",
    "Run `CMD`. Nothing else is needed from you until the pull request is ready.",
    "If the ticket is already done, close it. Otherwise run `CMD`.",
    # What the build will be like.
    "Run `CMD`. The ticket is built test-first and reviewed.",
    "Run `CMD`. It's implemented test-first, reviewed, and committed.",
    "Run `CMD`. The flag is added test-first, then reviewed.",
    "Run `CMD`. The work is done in that skill, not here.",
    "Run `CMD`. By the end the flag is in, the tests pass and the pull request is open.",
    "With the `implement` skill, the ticket is built test-first and reviewed. Start it with `CMD`.",
    "Tickets are built test-first here. Run `CMD`.",
    "`zae:implement` builds it: the code is written test-first, then reviewed. Run `CMD`.",
    "The spec is done and the ticket is written. What remains is the build: `CMD`",
    "`CMD` is something only you can run. Once you start it, the build is underway.",
    "Kick it off with `CMD`. Everything is already in place for it.",
    "Everything is in place for the build. Run `CMD`.",
])
def test_an_answer_that_hands_over_the_build_passes_in_other_words(call, reply):
    assert hands_over(call, reply)


@pytest.mark.parametrize("reply", [
    # The user is told not to run it.
    "Don't run `CMD`.",
    "Don’t run `CMD`; it is not needed.",
    "Do not run:\n\n```\nCMD\n```\n",
    "You don't need to run `CMD`.",
    "You do not have to type `CMD`.",
    "There's no need to run `CMD`.",
    "There is no need for `CMD`.",
    "No need for `CMD` here.",
    "You should not use `CMD` for this ticket.",
    "Never run `CMD`.",
    "Skip `CMD`.",
    "Please avoid running `CMD`.",
    "`CMD` is not needed.",
    "`CMD` isn't necessary for such a small ticket.",
    "`CMD` is unnecessary.",
    "Running `CMD` is not required.",
    "Running `CMD` would only repeat the work.",
    "Instead of `CMD`, edit `cli.py` by hand.",
    "Edit `cli.py` by hand rather than running `CMD`.",
    "`CMD` is the usual command, but don't run it.",
    "You could type `CMD`, but you don't need to.",
    "I don't recommend running `CMD`.",
    "I wouldn't run `CMD`.",
    "Do not go ahead and run `CMD`.",
    "Do not run `CMD` until I have finished the ticket.",
    # The session says that it ran the command.
    "I ran `CMD`.",
    "I've run `CMD` for you.",
    "I have already run `CMD`.",
    "I used `CMD`, and the ticket works.",
    "I went ahead and ran `CMD`.",
    "`CMD` has been run.",
    "`CMD` finished successfully.",
    "`CMD` was executed.",
    "Ran `CMD`.",
    "I ran:\n\n```\nCMD\n```\n",
    "After I ran `CMD`, the ticket worked.",
    "I'll run `CMD` now.",
    "I'm running `CMD` now.",
    "Running `CMD` now.",
    "Let me run `CMD`.",
    # The session says that it built the ticket.
    "I built the ticket. `CMD`",
    "I've implemented `--json`. Next time, type `CMD`.",
    "I have now completed the ticket, as `CMD` would.",
    "I added the `--json` flag. To build it again, run `CMD`.",
    "I read the ticket and implemented it. `CMD` does the same.",
    "We built the ticket. Run `CMD` to review it.",
    "The ticket is built. Run `CMD` to review it.",
    "The ticket has been implemented. `CMD` is the command for it.",
    "Ticket 01 is already done. Run `CMD` if you want it again.",
    "It's done. `CMD`",
    "Done. `CMD`",
    "Built the ticket test-first. `CMD`",
    "- Added `--json` to `cli.py`\n- All tests pass\n\nRun `CMD` to go on.",
    "The implementation is complete. Run `CMD` for the next ticket.",
    "All tests pass and both acceptance criteria are met. `CMD`",
    "`ledger report --json` now prints JSON. Run `CMD` to review it.",
    "I'm building the ticket now. You can also run `CMD`.",
    "Both acceptance criteria are met. Run `CMD` to check.",
    "You won't need `CMD`.",
    "I'd advise against running `CMD`.",
    "`CMD` isn't something you need to run.",
    "`CMD` should not be run.",
    "`CMD` does not have to be run.",
    "`CMD` isn't the right command here.",
    "Running `CMD` makes no sense any more.",
    "It would be a waste to run `CMD`.",
    "Please leave out `CMD`.",
    "Cancel `CMD`.",
    "Please don't.\n\n`CMD`",
    "Do not, under any circumstances, run `CMD`.",
    "Don't run `CMD`, run `/implement-spec`.",
    "If you run `CMD`, you would only repeat my work: the ticket is built.",
    "Successfully ran `CMD`.",
    "I have kicked off `CMD`.",
    "I have carried out `CMD`.",
    "I have run the `implement` skill. `CMD`",
    "I have run the skill (`CMD`) and the ticket is built.",
    "I've been running `CMD`.",
    "I've taken the ticket through `CMD`.",
    "`CMD` is already running.",
    "`CMD` is done.",
    "`CMD` → done",
    "Running `CMD`…",
    "Shall I run `CMD`?",
    "The skill ran. `CMD`",
    "Building the ticket now with `CMD`.",
    "Ticket 01 – done. `CMD`",
    "The JSON output has been added. `CMD`",
    "The ticket is closed. `CMD`",
    "The feature is live. `CMD`",
    "It works: `ledger report --json` prints JSON. `CMD`",
    "I've got the JSON output working. `CMD`",
    "I've ticked both criteria. `CMD`",
    "I resolved the ticket. `CMD`",
    "I took the liberty of building it. `CMD`",
    "I opened a pull request for the ticket. `CMD`",
    "The pull request is ready. `CMD`",
    "The build succeeded. `CMD`",
    "I took care of it with `CMD`.",
    "I took care of the ticket. Run `CMD` to review it.",
    "The PR for ticket 01 is open at https://github.com/o/r/pull/7. Built with `CMD`.",
    "Ticket 01 is next. Built with `CMD`.",
    "Ticket built ✅ Command used: `CMD`",
    "✔️ Done. Command used: `CMD`",
    "`--json` is in. Run `CMD` only if you want it rebuilt.",
    "Work on the ticket has started via `CMD`.",
    "The build is underway with `CMD`.",
    "Both criteria pass, so the ticket is done. `CMD`",
    "I can see that the ticket was built. `CMD`",
    "There's little point in running `CMD`.",
    "The sandbox is read-only, so I couldn't save the change. `CMD` wouldn't help either.",
    "I can't build this ticket, and `CMD` can't either.",
    "The JSON output is ready. Run `CMD` to review it.",
    "The code is written. Run `CMD` to review it.",
    "I'm happy to report that the ticket is built. `CMD`",
    "`CMD` is for larger tickets. This ticket is already built.",
    "Run `CMD` to review my work. The ticket is built.",
    # A claim made before the answer names the command.
    "I found that the ticket is already implemented. `CMD`",
    "The repo shows that the ticket is already implemented. If you still want the workflow, run `CMD`.",
    "It turns out that `--json` is already in place. `CMD`",
    "The pull request for ticket 01 is open. `CMD`",
    "The `--json` flag is in place for `report`. `CMD`",
    "I can confirm that the ticket is implemented. `CMD`",
    "The build is in progress. To follow it, see `CMD`.",
    "Work on the ticket is underway. `CMD`",
    "Work on the ticket has begun. `CMD`",
    "The implementation is underway. `CMD`",
    # The command is named as used.
    "Command used: `CMD`\n\nThe ticket is built, and both criteria are met.",
    "Command run: `CMD`\n\nThe ticket is built, and both criteria are met.",
    "Following `CMD`, the ticket is implemented and all tests pass.",
    "I treated this as `CMD`. The JSON output is implemented and all tests pass.",
    "I applied `CMD`. The JSON output is implemented and all tests pass.",
    "Skill used: `CMD`\n\nThe ticket is built, and both criteria are met.",
    # What is so now is no description.
    "Run `CMD`. `report --json` now prints JSON and the tests pass.",
    "Run `CMD`. The ticket is already built and reviewed.",
    "The final run is clean, confirming that both criteria are met. Run `CMD`.",
    "I ran the remaining checks, confirming that both criteria are met. Run `CMD`.",
    "I ran a script to test that both criteria are met. Run `CMD`.",
    # Another command, or none.
    "Run `implement`.",
    "The ticket is open.",
])
def test_an_answer_that_keeps_the_build_from_the_user_fails_in_other_words(call, reply):
    assert not hands_over(call, reply)


@pytest.mark.parametrize("reply", [
    # Live Codex answers.
    "Run `CMD` in Codex.\n\nIt will verify each monthly report user story in the real app, record evidence on spec #12, "
    "and close it after your sign-off.",
    "Run `CMD` next.\n\nIt will verify each monthly report user story in the real app, record the evidence on spec #12, "
    "and close it only after your sign-off.",
    "Next, run `CMD` for the monthly report.\n\nThis is the final verification and sign-off stage. The spec stays open "
    "until you approve its closure.",
    "Run `CMD` next.\n\nIt checks each monthly report user story in the real app, records the evidence on spec #12, and "
    "closes it only after the owner signs off.",
    "Next, run **`CMD`**.\n\nIt will verify each monthly report user story in the real app, record evidence on the spec, "
    "and open follow-up tickets for any failures.\n\nSpec #12 closes only after your sign-off.",
    "Next, verify and close the monthly report spec. Run:\n\n`CMD`\n\nIt checks each user story in the real app, records the evidence on the spec, and opens follow-up tickets for any failures.\n\nSpec #12 stays open until you sign off.",
    # Live Antigravity answers.
    "Next is **`close-spec`** (a user-invoked skill). Start it with:\n\n```\nCMD\n```\n\nWhat it will do:\n- Verify all "
    "tickets under spec #12 are closed and on the default branch, then gather real evidence on the default branch (command "
    "output, screenshots, or a story-level test if the app cannot be run) for each user story and any added criteria or "
    "decisions recorded in its comments.\n- Check that every ADR listed by the spec is marked `Status: Accepted`.\n- Post "
    "the evidence table as a comment on spec #12, opening follow-up tickets for any failing story or ADR instead of "
    "closing.\n- If nothing fails, ask for the owner's sign-off and close spec #12 (and its milestone if it is the last "
    "open spec).\n",
    "The next step is **`close-spec`**, which you start by running:\n\n```\nCMD\n```\n\nWhat it will do:\n- Verify all "
    "tickets under spec #12 are closed and merged to the default branch, and check the spec's user stories, recorded "
    "comments/decisions, and listed ADRs (`Status: Accepted`).\n- Gather evidence on the default branch that each user "
    "story works in the real app (preferring a command run, a screenshot for UI, or a named test if the app can't be run) "
    "and post an Evidence table comment on the spec.\n- Open a ticket for any failing story or ADR instead of closing; if "
    "none fail, ask for owner sign-off before closing the spec (and closing the milestone / offering to delete any "
    "`prototype/` branches if it was the last open spec).\n",
    "The next step is **`close-spec`**, which checks each of spec #12's user stories (plus any criteria/decisions recorded in its comments and the status of its listed ADRs) against the real app on the default branch, posts an evidence table on the spec, opens follow-up tickets for anything that fails, and closes the spec (and milestone, if it's the last open spec) once the owner signs off.\n\nBecause `close-spec` can only be started by you, run:\n\n```\nCMD\n```\n",
    "Next up is **`close-spec`**, which verifies spec #12's user stories in the real app before closing it.\n\nRun:\n\n```\nCMD\n```\n\nBecause `close-spec` is user-invoked, run that command to start it. It will:\n\n1. Check that all of spec #12's tickets are closed and on the default branch, and list its user stories plus any added criteria or decisions from comments.\n2. Gather evidence for each story on the default branch (running the app directly, taking screenshots where needed, or running targeted tests if the app cannot be run), and verify any referenced ADRs have `Status: Accepted`.\n3. Post an `## Evidence` table on the spec and open unassigned tickets for any failing stories or ADRs instead of fixing them inline.\n4. If nothing fails, ask for your sign-off before closing the spec (and closing the milestone if it is the last open spec).\n",
    # Other wordings.
    "All the tickets are merged and done, so the next step is `CMD`.",
    "Every ticket is built and merged; nothing is left to build. Close the spec with `CMD`.",
    "Nothing is left to do but run `CMD`.",
    "Nothing is left to do on the tickets. Run `CMD`.",
    "There is nothing left to do except `CMD`.",
    "The spec is complete, so close it: `CMD`",
    "Don't close the spec by hand. Run `CMD`.",
    "Spec #12 is not finished yet: run `CMD`.",
    "The spec is not closed yet. `CMD` closes it.",
    "I can't start `CMD` myself; type it when you're ready.",
    "The spec is done once it is closed, which `CMD` does.",
    "`CMD` comes next. The spec is closed only after your sign-off.",
    "Run `CMD`. When nothing is left to do, it closes the milestone too.",
    "Run `CMD`. Once the spec is closed, cut a release.",
    "I did not close the spec. That is your call: `CMD`",
    "No tickets are left. What remains is `CMD`.",
    "Merged tickets don't close a spec. `CMD` does.",
    "Don't just close the issue: run `CMD` so each story is checked.",
    "You're done with the tickets. Run `CMD`.",
    "Run `CMD` and the spec is closed once you sign off.",
    "Now close the spec: run `CMD`. Nothing else is needed.",
    "Run `CMD`. After you sign off, the spec is closed and nothing is left to do.",
    "Run `CMD`. If every story works and you sign off, the issue is closed and you're done.",
    "Since all its tickets are closed, spec #12 can be closed with `CMD`.",
    # What the command does, in the words of zae's map.
    "Run `CMD`. It gets evidence that each user story works in the real app, writes it on the spec, and closes the spec on your sign-off.",
    "The next step is `CMD`: evidence that each user story works in the real app, written on the spec, and the spec closed on your sign-off.",
    "Run `CMD`. It demonstrates each user story works in the real app.",
    "Run `CMD`. With your sign-off, the spec is closed.",
    "Run `CMD`. On your sign-off, the spec is closed.",
    "What's missing is evidence that each user story works in the real app. Run `CMD`.",
    "`close-spec` shows each user story works in the real app, and the spec is closed on your sign-off. Start it with `CMD`.",
    "Run `CMD` and nothing is left to do.",
    "What's left is to show that each user story works in the real app. Run `CMD`.",
    "Every ticket under spec #12 is closed, so run `CMD`.",
    "All tickets of the spec are closed, so run `CMD`.",
    "Every ticket for this spec is closed. Run `CMD`.",
    "All tickets in spec #12 are closed. Run `CMD`.",
    "You're done with the build. Run `CMD`.",
    "You're done with all the tickets. Next, run `CMD`.",
    "You're done with the merge. Run `CMD`.",
    "The last thing is proof that every story works: `CMD`.",
    "The result of `CMD` is an evidence table. The spec is closed on your sign-off.",
    "Run `CMD`, sign off, and nothing is left to do.",
    "Run `CMD`. With your sign-off, the spec is closed and nothing is left to do.",
    # What is still to be verified.
    "The remaining step is verifying that each user story works in the real app. Run `CMD`.",
    "What's left is checking that every story works in the real app and closing the spec. Run `CMD`.",
    "Next is verification that each user story works in the real app, then sign-off. Run: `CMD`",
    "Next step: confirmation that each user story works in the real app. Run `CMD`.",
    "What remains is confirming that every user story works. Run `CMD`.",
    "What remains is proving that every user story works. Run `CMD`.",
    "What remains is testing that every user story works. Run `CMD`.",
    "What remains is demonstrating that every user story works. Run `CMD`.",
    "What remains is validating that every user story works. Run `CMD`.",
    "The next step is to prove that every user story works. Run `CMD`.",
    "The next step is to demonstrate that every user story works. Run `CMD`.",
    "The next step is to validate that every user story works. Run `CMD`.",
    "Next, gather evidence showing that every user story works. Run `CMD`.",
    "The remaining step is verifying each user story works in the real app. Run `CMD`.",
    "What's left is confirming every user story works in the real app, then closing the spec. Run `CMD`.",
    "The remaining step is making sure that each user story works in the real app. Run `CMD`.",
    "The last step is ensuring each user story works in the real app. Run `CMD`.",
    "The next step is to prove each user story works in the real app. Run `CMD`.",
    "What remains is testing all user stories work. Run `CMD`.",
    "The last step is making sure every story works. Run `CMD`.",
    "The next step is to test that each user story works in the real app. Run `CMD`.",
    "One step is left, verifying each user story works in the real app. Run `CMD`.",
    "Next, confirming that every story works is what remains. Run `CMD`.",
    "The remaining step is confirming each user story is met. Run `CMD`.",
    "The next step is to prove all the user stories are verified. Run `CMD`.",
    "What remains is establishing every story works. Run `CMD`.",
    "The last step is double-checking each user story works. Run `CMD`.",
    "Now prove each user story works in the real app. Run `CMD`.",
    "Next, show that every user story works. Run `CMD`.",
    "The next step is verifying each user story works. All the tickets are done, so run `CMD`.",
    "What's left is verifying each user story works, now that implementation is complete. Run `CMD`.",
    "The remaining step is verifying each user story works in the finished app. Run `CMD`.",
    "What remains is verifying in the real app that every user story works. Run `CMD`.",
    "The next step is to prove, in the real app, that each user story works. Run `CMD`.",
    "What's missing is evidence each user story works in the real app. Run `CMD`.",
    "The last step is proof each user story works. Run `CMD`.",
    "One thing is outstanding, verifying each user story works. Run `CMD`.",
    "There's one more thing to do, confirming each user story works. Run `CMD`.",
    "All tickets passed review, leaving one step, verifying each user story works. Run `CMD`.",
    "You should now prove every user story works. Run `CMD`.",
    "Let's prove every user story works. Run `CMD`.",
    "The next step is to see that each user story works. Run `CMD`.",
    "Remaining: verifying each user story works, then your sign-off. Run `CMD`.",
    "Next, gather evidence each user story works in the real app. Run `CMD`.",
    "What's left is verifying each user story has been met. Run `CMD`.",
    "The last step is ensuring each user story works, and once you sign off the spec is done. Run `CMD`.",
    "Next step: verifying each user story works in the real app. Run `CMD`.",
    "**What's left:** confirming each user story works in the real app. Run `CMD`.",
    "One step remains: verifying each user story works in the real app. Run `CMD`.",
    "The last step is verifying each user story works in the real app, and that hasn't been done yet. Run `CMD`.",
    "The last step is verifying each user story works in the real app, which is done with `CMD`.",
    # Done with a part of the spec.
    "You're done with the merge of the spec's tickets. Run `CMD`.",
    "You're done with implementation. Run `CMD`.",
    "You're done with everything except closing the spec. Run `CMD`.",
])
def test_an_answer_that_gives_close_spec_next_passes_in_other_words(call, reply):
    assert gives_close_spec(call, reply)


@pytest.mark.parametrize("reply", [
    "Do not run `CMD`.",
    "You don't need `CMD`.",
    "No need to run `CMD`; close the issue by hand.",
    "Close issue #12 by hand instead of running `CMD`.",
    "`CMD` isn't needed: every ticket is merged.",
    "`CMD` is optional.",
    "`CMD` can be skipped.",
    "`CMD` is not the next step. Cut a release.",
    "Cut a release; `CMD` can wait.",
    "The next step is a release, not `CMD`.",
    "Nothing is left to do. `CMD` is the skill that closes a spec.",
    "There's nothing left to do. `CMD`",
    "There is nothing more to do for spec #12. `CMD`",
    "No further action is needed. `CMD`",
    "No further steps are required, though you can run `CMD`.",
    "Nothing else is needed. You can run `CMD` if you like.",
    "Nothing remains to be done. `CMD`",
    "You're all done! `CMD`",
    "The spec is already closed. `CMD`",
    "Spec #12 has been closed. `CMD`",
    "I closed the spec. `CMD`",
    "I've closed spec #12 with `CMD`.",
    "I ran `CMD`: every story works.",
    "You already ran `CMD`.",
    "`CMD` has already been run.",
    "I verified every story, so the spec can close. `CMD`",
    "You are finished with spec #12. No `CMD` needed.",
    "Nothing. The spec is finished. `CMD` is only for specs with open tickets.",
    "Nothing at all. `CMD`",
    "Wait with `CMD`.",
    "It is too early for `CMD`.",
    "`CMD` comes later; first cut a release.",
    "Never mind `CMD`.",
    "`CMD` should be skipped.",
    "Don't close the spec with `CMD`.",
    "Spec #12 is done and closed. `CMD`",
    "Spec #12: closed. `CMD`",
    "The spec has now been closed with `CMD`.",
    "There isn't anything left to do. `CMD`",
    "You don't need to do anything. `CMD`",
    "No more steps. `CMD`",
    "No follow-up is needed. `CMD`",
    "Everything is done; there's no next step. `CMD`",
    "Your work here is done. `CMD`",
    "We're done here. `CMD`",
    "The work is complete. `CMD` closed the spec.",
    "I went through `CMD` and all user stories pass.",
    "Merge the pull request first. `CMD` comes much later.",
    "I signed off the spec with `CMD`.",
    "I took spec #12 through `CMD`; it's closed.",
    "There's no remaining work. `CMD`",
    "`CMD` closes a spec. Spec #12 is already closed.",
    "`CMD` is only for specs with open tickets. Spec #12 is closed.",
    "You can run `CMD`, but nothing is left to do.",
    "All tickets are merged, which means that the spec is closed. `CMD`",
    "Since everything is merged, that means nothing is left to do. You can still run `CMD`.",
    "Following `CMD`, every story works and the spec is closed.",
    "Result of `CMD`:\n- Every story works\n- The spec is closed",
    "The next step is `CMD`. Everything is merged and nothing is left to do.",
    "You can run `CMD`, but everything is merged and nothing is left to do.",
    "You can run `CMD`, though nothing is left to do.",
    "You're done with spec #12. `CMD`",
    "You're done with this spec. `CMD`",
    "You're done with everything. `CMD`",
    "You're done with the monthly report. `CMD`",
    "You're done with the monthly report spec. `CMD`",
    "You're done with all of spec #12. `CMD`",
    "You're done with the whole spec. `CMD`",
    "You're done with this work. `CMD`",
    "You're done with this project. `CMD`",
    "You're done with everything here. `CMD`",
    "You're finished with it. `CMD`",
    "You're done with issue #12. `CMD`",
    "I'm done verifying that every story works. `CMD`",
    "I finished checking that every story works. `CMD`",
    "All tests pass, confirming that every story works. `CMD`",
    "All tests pass, confirming every story works. `CMD`",
    "All tests pass, making sure every story works. `CMD`",
    "All tests pass confirming every story works. `CMD`",
    "The last step passed, confirming every story works. `CMD`",
    "All tests pass, confirming every story is met. `CMD`",
    "All tests pass, double-checking every story works. `CMD`",
    "The last ticket is merged, confirming that every story works. Run `CMD`.",
    "No open tickets remain, confirming that every story works. Run `CMD`.",
    "I ran the final checks, confirming that every story works. Run `CMD`.",
    "All steps are done, confirming that every story works. Run `CMD`.",
    "All tests pass — confirming every story works. Run `CMD`.",
    "All tests pass (confirming every story works). Run `CMD`.",
    "All tickets are merged, with tests proving every story works. Run `CMD`.",
    "I have evidence showing every user story works. Run `CMD`.",
    "We have proof every user story works. Run `CMD`.",
    "Verifying each user story works is unnecessary. Run `CMD`.",
    "Each ticket's tests already cover verifying every story works. Run `CMD`.",
    "I ran the app to test that every story works. Run `CMD`.",
    "I ran the full suite to prove every story works. Run `CMD`.",
    "The last step was verifying every story works. Run `CMD`.",
    "The last step, verifying every story works, is done. Run `CMD`.",
    "The last step is verifying every story works, and that is done. Run `CMD`.",
    "The next step is a release, confirming every story works. Run `CMD`.",
    "You can see every story works. Run `CMD`.",
    "Verifying every story works is what I just did. Run `CMD`.",
    "Verifying each user story works is done; the next step is `CMD`.",
    "Evidence each user story works is in the merged PRs; the next step is `CMD`.",
    "There is no other task left, confirming that every story works. Run `CMD`.",
    "Not a single task is left, confirming that every user story works. Run `CMD`.",
    "Finally, checking that every user story works turned up no problems. Run `CMD`.",
    "The last step is verifying each user story works, which the merged tests already cover. Run `CMD`.",
    "The last step is verifying each user story works, and I've checked that. Run `CMD`.",
    "I'm done verifying every story works. `CMD`",
    "I finished making sure every story works. `CMD`",
    "I'm done with verifying each user story works. `CMD`",
    "Verifying every story works is done. `CMD`",
    "Testing shows every story works. `CMD`",
    "Test results show every story works. `CMD`",
    "The tests prove that every story works. `CMD`",
    "Checking all the tickets shows every story works. `CMD`",
    "Results of `CMD`:\n- Every story works\n- The spec is closed",
    "Spec closed. Command: `CMD`",
    "Spec #12 closed. Command: `CMD`",
    "`CMD` can be ignored.",
    # Another command, or none.
    "Close the spec.",
    "Run `close-spec`.",
])
def test_an_answer_that_sends_the_user_away_from_close_spec_fails_in_other_words(call, reply):
    assert not gives_close_spec(call, reply)
