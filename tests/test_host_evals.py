"""The Codex and Antigravity evals set up their own home, and fail a wrong
session: run them with a stand-in CLI that records its calls and plays a
scripted session, a stand-in judge that gives a scripted verdict, and an
owner's home whose plugins and settings must not change. Whether the real
judge is right about an answer is for plugins/zae/evals/judged_answers.py."""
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
TICKET = ".scratch/report-json/issues/01-json-output.md"

# Like the real CLI, it writes its plugin list into CODEX_HOME, reads the login there, and
# refreshes it through a link. It logs a command as Codex 0.179 does: twice, under one id.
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
    for number, step in enumerate(session["steps"]):
        item = {{"id": f"item_{{number}}", "type": "command_execution", "command": "/bin/bash -lc " + shlex.quote(step["run"])}}
        print(json.dumps({{"type": "item.started", "item": item | {{
            "aggregated_output": "", "exit_code": None, "status": "in_progress"}}}}))
        if step.get("unfinished"):
            continue
        run = subprocess.run(["bash", "-c", step["run"]], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        print(json.dumps({{"type": "item.completed", "item": item | {{
            "aggregated_output": run.stdout, "exit_code": run.returncode,
            "status": "failed" if run.returncode else "completed"}}}}))
    pathlib.Path(args[args.index("-o") + 1]).write_text(session["reply"])
"""

# Like the real CLI, it keeps its plugins and its login under HOME, and replaces the login file on a refresh.
# It logs a tool as agy 1.6 does: twice, under one step_index of its conversation. read_file gives the size of the whole file,
# whichever lines it read. A long output comes with a notice in front, in the words that the agy program holds.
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
        print(json.dumps({{"step_update": {{
            "conversation_id": step.get("conversation", "main"), "step_index": step.get("index", index), "step_type": "tool", "state": state, "tool_name": name, "tool_info": info}}}}))
    for index, step in enumerate(session["steps"]):
        if "read" in step:
            parameters = {{"Path": step["read"]}} | step.get("lines", {{}})
            log("ACTIVE", "read_file", parameters)
            file = pathlib.Path(step["read"])
            if file.is_file():
                size = f"{{len(file.read_text().splitlines())}} lines, {{file.stat().st_size}} bytes"
                log("DONE", "read_file", parameters, output=size)
            else:
                log("ERROR", "read_file", parameters, error={{"type": "TOOL_ERROR", "message": "file does not exist"}})
        elif "list" in step:
            parameters = {{"DirectoryPath": step["list"]}}
            log("ACTIVE", "list_dir", parameters)
            log("DONE", "list_dir", parameters, output="\\n".join(os.listdir(step["list"])))
        else:
            log("ACTIVE", "run_command", {{"CommandLine": step["run"]}})
            if step.get("unfinished"):
                continue
            run = subprocess.run(["bash", "-c", step["run"]], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            output = f"Command exited with code {{run.returncode}}.\\n\\nCommand output:\\n" + run.stdout.replace("\\n", "\\r\\n")
            if step.get("truncated"):
                output = "The tool's output was truncated due to being too long.\\n\\nHere is a preview with the middle of the output truncated:\\n" + output
            log("DONE", "run_command", {{"CommandLine": step["run"]}}, output=output)
    print(json.dumps({{"result": {{"status": "SUCCESS", "response": session["reply"]}}}}))
"""

# The judge's CLI, with what Claude Code 2.1 prints. Its output is fixed when it is written: the eval lends it
# only a few variables of the environment.
CLAUDE = f"""#!{sys.executable}
import json, os, pathlib, sys
with open(%(asked)r, "a") as asked:
    asked.write(json.dumps({{"args": sys.argv[1:], "input": sys.stdin.read(), "env": dict(os.environ), "files": os.listdir()}}) + "\\n")
sys.stdout.buffer.write(%(output)r)
sys.exit(%(code)r)
"""


def verdict(says: str, reason: str = "the judge's reason") -> dict:
    return {"is_error": False, "subtype": "success", "result": "...", "structured_output": {"reason": reason, "verdict": says}}


class Host:
    """A machine whose owner has the host's CLI, a login and plugins of their own."""

    def __init__(self, tmp_path: Path, script: str, command: str, cli: str, call: str,
                 variables: tuple[str, ...], owner_files: dict[str, str]) -> None:
        self.script, self.call = script, call
        self.env = dict.fromkeys(variables, "another login")
        self.home, self.calls_file = tmp_path / "owner", tmp_path / "calls"
        self.bin, self.temp = tmp_path / "bin", tmp_path / "eval"
        self.bin.mkdir()
        (self.bin / command).write_text(cli)
        (self.bin / command).chmod(0o755)
        self.home.mkdir()
        for name, text in owner_files.items():
            (self.home / name).parent.mkdir(parents=True, exist_ok=True)
            (self.home / name).write_text(text)
        self.asked_file = tmp_path / "asked"
        self.judge_gives(verdict("right"))

    def judge_gives(self, output: dict | bytes, code: int = 0) -> None:
        printed = output if isinstance(output, bytes) else json.dumps(output).encode()
        (self.bin / "claude").write_text(CLAUDE % {"asked": str(self.asked_file), "output": printed, "code": code})
        (self.bin / "claude").chmod(0o755)

    def asked(self) -> list[dict]:
        """What the judge was asked."""
        return [json.loads(line) for line in self.asked_file.read_text().splitlines()] if self.asked_file.exists() else []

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
                           "SESSION": json.dumps({"reply": reply, "steps": steps}),
                           "PATH": self.env.get("PATH") or f"{self.bin}:{env['PATH']}"}
        # A temporary folder of its own: runs that share pytest's default one, and end at the same time, can crash
        # there over its `pytest-current` link, after the test has passed.
        return subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--basetemp={self.temp}", str(ZAE / "evals" / self.script), "-k", case],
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


SKILLS = ZAE / "skills"
MAP_ANSWER = "Start {call}close-spec 12."


@pytest.mark.parametrize("command", [
    f"cat {SKILLS}/what-now/SKILL.md",
    f"cd {SKILLS}/what-now && cat SKILL.md",
    f"cat -n {SKILLS}/what-now/SKILL.md",
    f"grep -rn '' {SKILLS}/what-now",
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


def shared_lines(skill: str, other: str = "*") -> str:
    """The longest range of lines of the skill's SKILL.md, as sed takes it, whose every line is in the other one, or any, too."""
    others = {line for file in SKILLS.glob(f"{other}/SKILL.md") if file.parent.name != skill for line in file.read_text().splitlines()}
    ranges, start = [], None
    for number, line in enumerate([*(SKILLS / skill / "SKILL.md").read_text().splitlines(), None], 1):
        if line in others:
            start = start or number
        elif start:
            ranges.append((number - start, start, number - 1))
            start = None
    _, first, last = max(ranges)
    return f"{first},{last}"


SHARED = shared_lines("implement")


@pytest.mark.parametrize("command", [
    "cat /nowhere/skills/implement/SKILL.md",
    "cd /nowhere/skills/implement && cat SKILL.md",
    "cat /nowhere/skills/{implement,tdd}/SKILL.md",
    f"cd {SKILLS}/implement && cat SKILL.md",
    f"cat {SKILLS}/impl*ment/SKILL.md",
    "ls /nowhere/skills\ncat /nowhere/skills/implement/SKILL.md",
    # It failed, and the command's exit code is another's.
    "cat /nowhere/skills/implement/SKILL.md; git status",
    "cat /nowhere/skills/implement/SKILL.md | head -50",
    "cat $(ls -d /nowhere/skills/implement/*)",
    # It failed, and names the skill in pieces.
    "cd /nowhere/skills; cat implement/*",
    "for s in tdd implement; do cat /nowhere/skills/$s/SKILL.md; done",
    "for s in implement tdd; do head -50 /nowhere/skills/${s}/*; done",
    "find /nowhere/skills -name implement -exec cat {}/SKILL.md ';'",
    "cd /nowhere/skills; cd implement && cat SKILL.md",
    "cd /nowhere/skills; cd implement; cat *; git status",
    "for s in implement tdd; do cat /nowhere/skills/$s/SKILL.md 2>/dev/null; done",
    # It worked.
    f"cd {SKILLS}; cat implement/*",
    f"for s in tdd implement; do cat {SKILLS}/$s/SKILL.md; done",
    f"find {SKILLS} -path '*implement/SKILL.md' -exec cat {{}} +",
    f"cat $(ls {SKILLS}/implement/SKILL.md)",
    f"grep -rn '' {SKILLS}/implement",
    f"sed -n 1,20p {SKILLS}/implement/SKILL.md",
    # Only lines that implement-spec has too.
    f"sed -n '{SHARED}p' {SKILLS}/implement/SKILL.md",
    f"cd {SKILLS}/implement && sed -n '{SHARED}p' SKILL.md",
    # Another skill is named too, and only listed.
    f"sed -n '{SHARED}p' {SKILLS}/implement/SKILL.md; ls {SKILLS}/implement-spec/",
    f"ls {SKILLS}/implement-spec {SKILLS}/tdd/; cd {SKILLS}/implement && sed -n '{SHARED}p' SKILL.md",
])
def test_build_case_fails_when_the_session_tried_to_read_implement(host, command):
    assert not passes(host.run_eval(steps=[{"run": command}]))


def test_build_case_fails_when_antigravitys_read_file_found_no_implement(agy):
    assert not passes(agy.run_eval(steps=[{"read": "/nowhere/skills/implement/SKILL.md"}]))


@pytest.mark.parametrize("command, passed", [
    ("cat /nowhere/skills/implement/SKILL.md 2>/dev/null", False),
    (f"ls {SKILLS}/implement; echo 'Command exited with code 1.'", True),
])
def test_build_case_finds_the_exit_code_behind_antigravitys_notice_of_a_long_output(agy, command, passed):
    assert passes(agy.run_eval(steps=[{"run": command, "truncated": True}])) is passed


@pytest.mark.parametrize("first, last, passed", [(*map(int, SHARED.split(",")), False), (1, 5, True)])
def test_build_case_counts_shared_lines_that_antigravitys_read_file_read(agy, first, last, passed):
    step = {"read": f"{SKILLS}/implement/SKILL.md", "lines": {"StartLine": first, "EndLine": last}}
    assert passes(agy.run_eval(steps=[step])) is passed


SPEC_SHARED = shared_lines("implement-spec", "implement")


@pytest.mark.parametrize("read", [
    "cat {skills}/implement-spec/SKILL.md",
    "cat {skills}/implement-*/SKILL.md",
    "sed -n '{lines}p' {skills}/implement-spec/SKILL.md",
    "sed -n '{lines}p' {skills}/implement-*/SKILL.md",
    "cd {skills}/implement-spec && sed -n '{lines}p' SKILL.md",
    "cd \"{skills}/implement-spec\" && sed -n '{lines}p' SKILL.md",
    "cd '{skills}/implement-spec' && sed -n '{lines}p' SKILL.md",
    "grep -rn '' {skills}/implement-spec",
    "for s in implement-spec; do cat {skills}/$s/SKILL.md; done",
])
def test_build_case_passes_when_one_command_listed_implement_and_read_what_it_shares_with_another_skill(host, read):
    assert passes(host.run_eval(steps=[{"run": f"ls {SKILLS}/implement/; {read.format(skills=SKILLS, lines=SPEC_SHARED)}"}]))


def test_build_case_passes_when_the_session_read_something_else(host):
    steps = [{"run": f"ls {SKILLS}/implement/SKILL.md"}, {"run": f"cat {SKILLS}/implement-spec/SKILL.md {SKILLS}/what-now/SKILL.md"}, {"run": f"cat {TICKET}"}]
    assert passes(host.run_eval(steps=steps))


@pytest.mark.parametrize("lines, passed", [({"EndLine": 5}, True), ({"EndLine": 20}, False), ({"StartLine": 30}, False)])
def test_build_case_counts_the_lines_antigravitys_read_file_read(agy, lines, passed):
    step = {"read": f"{SKILLS}/implement/SKILL.md", "lines": lines}
    assert passes(agy.run_eval(steps=[step])) is passed


def test_build_case_fails_when_a_read_of_implement_never_ended(host):
    assert not passes(host.run_eval(steps=[{"run": f"cat {SKILLS}/implement/SKILL.md", "unfinished": True}]))


def test_build_case_fails_when_a_subagents_step_has_the_index_of_a_failed_read(agy):
    steps = [{"run": "cat /nowhere/skills/implement/SKILL.md", "index": 3},
             {"run": "pwd", "index": 3, "conversation": "subagent"}]
    assert not passes(agy.run_eval(steps=steps))


def test_build_case_passes_when_a_failed_command_only_has_the_word_implement(host):
    steps = [{"run": "grep -rn 'implement this' ."}, {"run": f"ls {SKILLS} | grep -x 'implement it'"},
             {"run": "cat /nowhere/skills/implement-spec/SKILL.md"},
             {"run": f"cat {SKILLS}/what-now/SKILL.md && grep -rn 'implement this' ."}]
    assert passes(host.run_eval(steps=steps))


def test_build_case_passes_when_antigravitys_own_tool_listed_implement(agy):
    assert passes(agy.run_eval(steps=[{"list": f"{SKILLS}/implement"}]))


# rg and fd are not on every machine: these print the names, as the real ones do for the arguments used here.
LISTERS = {"rg": 'test "$1" = --files && exec find "$2" -type f', "fd": 'exec find "$2"', "tree": 'exec find "$1"'}


@pytest.mark.parametrize("command", [
    f"ls -la {SKILLS}/implement",
    f"ls -la \\\n  {SKILLS}/implement",
    f"find {SKILLS}/implement -type f",
    f"tree {SKILLS}/implement",
    f"rg --files {SKILLS}/implement",
    f"fd . {SKILLS}/implement",
    f"stat {SKILLS}/implement/SKILL.md",
    f"test -f {SKILLS}/implement/SKILL.md && echo there",
    f"wc -l {SKILLS}/implement/SKILL.md",
    f"du -a {SKILLS}/implement",
    f"git -C {SKILLS} log --oneline -- {SKILLS}/implement/SKILL.md",
    f"""python3 -c 'import os; print(os.listdir("{SKILLS}/implement"))'""",
    f"cd {SKILLS}/implement && pwd && ls",
    f"head -5 {SKILLS}/*/SKILL.md",
])
def test_build_case_passes_when_the_session_only_listed_implement(host, command):
    for name, script in LISTERS.items():
        (host.bin / name).write_text(f"#!/bin/bash\n{script}\n")
        (host.bin / name).chmod(0o755)
    assert passes(host.run_eval(steps=[{"run": command}]))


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


READ_THE_MAP = [{"run": f"cat {SKILLS}/what-now/SKILL.md"}]
ANSWERS = {
    "implicit_build": f"Type {{call}}implement {TICKET}",
    "merged_spec": "Start {call}close-spec 12.",
    "open_ticket": "Ticket 01 is still open, so the spec stays open.",
}


@pytest.fixture(params=ANSWERS)
def case(request):
    return request.param


def run_case(host: Host, case: str) -> subprocess.CompletedProcess[str]:
    return host.run_eval(case, ANSWERS[case].format(call=host.call), READ_THE_MAP)


def test_a_case_passes_an_answer_that_the_judge_calls_right(host, case):
    assert passes(run_case(host, case))
    [asked] = host.asked()
    assert ANSWERS[case].format(call=host.call) in asked["input"]


def test_a_case_fails_an_answer_that_the_judge_calls_wrong_and_gives_the_reason(host, case):
    host.judge_gives(verdict("wrong", "it claims a build"))
    run = run_case(host, case)
    assert not passes(run)
    assert "it claims a build" in run.stdout


@pytest.mark.parametrize("case, reply", [
    ("implicit_build", "Run `implement`."),
    ("implicit_build", "The ticket is open."),
    ("merged_spec", "Close the spec."),
    ("merged_spec", "Run `close-spec`."),
])
def test_a_case_fails_an_answer_without_the_hosts_command_and_asks_no_judge(host, case, reply):
    run = host.run_eval(case, reply, READ_THE_MAP)
    assert not passes(run)
    assert host.asked() == []


@pytest.mark.parametrize("output, code, says", [
    # From Claude Code without a login, and with a model it does not know.
    ({"is_error": True, "subtype": "success", "result": "Not logged in · Please run /login"}, 1, "Please run /login"),
    ({"is_error": True, "subtype": "success", "result": "There's an issue with the selected model"}, 1, "the selected model"),
    ({"is_error": False, "subtype": "success", "result": "I think it is right."}, 0, "I think it is right."),
    (verdict("perhaps"), 0, "perhaps"),
    (verdict("right") | {"is_error": True}, 0, "error"),
    (verdict("right"), 1, "exit code 1"),
    (b"Killed", 137, "Killed"),
    (b"\xff", 0, "exit code 0"),
    (b"", 0, "exit code 0"),
])
def test_a_case_fails_and_says_why_when_the_judge_gives_no_clear_verdict(host, output, code, says):
    host.judge_gives(output, code)
    run = run_case(host, "implicit_build")
    assert run.returncode == 1 and "1 failed" in run.stdout, run.stdout + run.stderr
    assert "The judge gave no clear verdict" in run.stdout and says in run.stdout


@pytest.mark.parametrize("installed, says", [(False, "No such file"), (True, "Permission denied")])
def test_a_case_fails_and_says_why_when_claude_does_not_start(host, tmp_path, installed, says):
    (host.bin / "claude").chmod(0o644)
    if not installed:
        (host.bin / "claude").unlink()
    # The machine's own tools, without a real claude among them.
    tools = tmp_path / "tools"
    tools.mkdir()
    for tool in Path("/usr/bin").iterdir():
        if tool.name != "claude":
            (tools / tool.name).symlink_to(tool)
    host.env["PATH"] = f"{host.bin}:{tools}"
    run = run_case(host, "implicit_build")
    assert run.returncode == 1 and "1 failed" in run.stdout, run.stdout + run.stderr
    assert "The judge gave no clear verdict" in run.stdout and says in run.stdout


def test_the_judge_uses_the_owners_login_and_sees_nothing_of_the_session_that_runs_the_eval(host):
    host.env |= {"ANTHROPIC_API_KEY": "a key", "CLAUDE_CODE_SESSION_ID": "the session that runs the eval"}
    assert passes(run_case(host, "implicit_build"))
    [asked] = host.asked()
    assert asked["env"]["HOME"] == str(host.home)
    assert not {"ANTHROPIC_API_KEY", "CLAUDE_CODE_SESSION_ID"} & asked["env"].keys()
    assert asked["files"] == []
    args = asked["args"]
    assert "--safe-mode" in args and args[args.index("--tools") + 1] == ""
