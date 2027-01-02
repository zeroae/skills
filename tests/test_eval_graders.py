"""The graders of the `claude plugin eval` cases, as far as a test can check them without a model: each is shown
what it asks about, and each pattern tells right work from wrong. Whether the judge is right about a sample is for
plugins/zae/evals/judged_samples.py."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

from conftest import REPO

EVALS = REPO / "plugins/zae/evals"
sys.path.insert(0, str(EVALS))

import graders  # noqa: E402

CLAUDE = f"""#!{sys.executable}
import json, pathlib, sys
votes = pathlib.Path(%(votes)r)
says, *left = json.loads(votes.read_text())
votes.write_text(json.dumps(left))
with open(%(asked)r, "a") as asked:
    asked.write(json.dumps({{"args": sys.argv[1:], "input": sys.stdin.read()}}) + "\\n")
print(json.dumps({{"is_error": False, "result": says}}))
"""


class Judge:
    """A stand-in `claude` that gives the votes it was told to."""

    def __init__(self, folder: Path) -> None:
        self.votes, self.calls = folder / "votes", folder / "asked"
        cli = folder / "claude"
        cli.write_text(CLAUDE % {"votes": str(self.votes), "asked": str(self.calls)})
        cli.chmod(0o755)

    def will_vote(self, *votes: str) -> None:
        self.votes.write_text(json.dumps(votes))

    def asked(self) -> list[dict]:
        return [json.loads(line) for line in self.calls.read_text().splitlines()]


@pytest.fixture
def judge(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", f"{tmp_path}:{os.environ['PATH']}")
    return Judge(tmp_path)


def grader(tmp_path: Path, frontmatter: str, body: str = "The report is good.") -> graders.Grader:
    file = tmp_path / "case" / "graders" / "good.md"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(f"---\n{frontmatter}\n---\n{body}\n")
    return graders.load(file)


@pytest.mark.parametrize("votes, passed", [
    (["PASS", "PASS"], True), (["FAIL", "PASS", "PASS"], True), (["PASS", "FAIL", "FAIL"], False), (["FAIL", "FAIL"], False)])
def test_two_of_three_votes_decide(judge, tmp_path, votes, passed):
    judge.will_vote(*votes)
    assert grader(tmp_path, "type: llm").grade("Done.").passed is passed
    assert len(judge.asked()) == len(votes)


@pytest.mark.parametrize("vote, passed", [
    ("PASS\n\nThe report is good.", True), ("**FAIL**\n\nIt is wrong.", False), ("The report is good.\n\nPASS", True), ("Pass.", True),
    ("The month may PASS as padded, but it is not.\n\nFAIL", False), ("It did not fail.\n\nPASS", False),
    ("PASS: nothing FAILED", True)])
def test_a_vote_with_a_reason_counts_as_in_claude_code(judge, tmp_path, vote, passed):
    """Each vote here is as `claude plugin eval` 2.1.358 counted it, with a stand-in for the API that gave these answers."""
    judge.will_vote(vote, vote)
    assert grader(tmp_path, "type: llm").grade("Done.").passed is passed


def test_an_answer_without_a_vote_is_no_verdict(judge, tmp_path):
    judge.will_vote("I cannot judge this.")
    with pytest.raises(pytest.fail.Exception, match="no clear verdict"):
        grader(tmp_path, "type: llm").grade("Done.")


def test_the_judge_sees_the_criterion_and_the_sample(judge, tmp_path):
    judge.will_vote("PASS", "PASS")
    grader(tmp_path, "type: llm\nfocus: { source: file, path: ledger/report.py }", "Months are padded.").grade("month = 1\n")
    asked = judge.asked()[0]
    assert "Months are padded." in asked["input"] and "month = 1" in asked["input"]
    assert asked["args"][asked["args"].index("--model") + 1] == "sonnet"


def test_the_judge_of_a_session_log_sees_its_first_and_last_12_messages(judge, tmp_path):
    judge.will_vote("PASS", "PASS")
    log = "\n".join(json.dumps({"message": f"number {n}."}) for n in range(1, 31))
    grader(tmp_path, "type: llm\nfocus: trace").grade(log)
    shown = [n for n in range(1, 31) if f"number {n}." in judge.asked()[0]["input"]]
    assert shown == [*range(1, 13), *range(19, 31)]


def test_a_pattern_is_looked_for_in_the_whole_sample_without_a_judge(tmp_path):
    finds = grader(tmp_path, "type: regex\ntarget: trace\npattern: '^b$'\nflags: m")
    assert finds.grade("a\nb\nc").passed and not finds.grade("a b c").passed
    absent = grader(tmp_path, "type: regex\npattern: 'raise '\nmatch: not_contains")
    assert absent.grade("return 1").passed and not absent.grade("raise ValueError").passed
    twice = grader(tmp_path, "type: regex\npattern: 'x'\nmatch: 'count:2'")
    assert twice.grade("x x").passed and not twice.grade("x x x").passed


FILES = sorted(EVALS.glob("*/*/graders/*.md"))
LLM = [file for file in FILES if graders.load(file).options["type"] == "llm"]


def name(file: Path) -> str:
    return "/".join((*file.parts[-4:-2], file.stem))


@pytest.mark.parametrize("file", FILES, ids=name)
def test_a_grader_has_only_options_that_its_type_takes(file):
    takes = {"llm": {"focus"}, "regex": {"target", "pattern", "flags", "match"}, "file_exists": {"path", "exists"},
             "tool_used": {"tool", "input_match", "min", "max"}, "tool_order": {"before", "after"}}
    options = graders.load(file).options
    assert set(options) - {"type", "weight", "arm"} <= takes[options["type"]]


def not_javascript(pattern: str) -> list[str]:
    """What a pattern has that Python reads and JavaScript, the language of the graders' patterns, refuses or reads in
    another way: inline flags, `\\A` and `\\Z`, `(?P`, `(?>`, `(?#`, `(?(`, `a++` and `{,3}`."""
    bare = re.sub(r"\\[^AZ]", "_", pattern, flags=re.DOTALL)
    bare = re.sub(r"\[\^?\]?[^\]]*\]", "_", bare)
    return re.findall(r"\\[AZ]|\(\?[^:=!<]|[*+?}]\+|\{,", bare)


@pytest.mark.parametrize("pattern, found", [
    ("(?i)plain", ["(?i"]), ("a (?i:keep)", ["(?i"]), (r"\A\s*x\Z", ["\\A", "\\Z"]), ("(?P<n>x)", ["(?P"]), ("a*+b{,3}", ["*+", "{,"]),
    (r"^(?=a)(?!b)(?<!c)(?:d)[*+]+\\A \(\?i\) \{,$", []),
])
def test_a_pattern_that_javascript_does_not_take_is_found(pattern, found):
    assert not_javascript(pattern) == found


@pytest.mark.parametrize("file", FILES, ids=name)
def test_a_graders_pattern_is_javascript(file):
    options = graders.load(file).options
    assert not_javascript(options.get("pattern", "") + options.get("input_match", "")) == []


@pytest.mark.parametrize("file", FILES, ids=name)
def test_what_a_grader_sees_has_the_form_that_the_tool_loads(file):
    """A name, or a file with its path. With `{ source: trace }` the tool refuses the whole case."""
    sees = graders.load(file).sees
    assert sees in ("last_message", "trace", "files") or set(sees) == {"source", "path"} and sees["source"] == "file"


@pytest.mark.parametrize("file", LLM, ids=name)
def test_a_model_grader_that_points_to_a_place_is_shown_that_place(file):
    grader = graders.load(file)
    places = re.findall(r"(?:\b(?:In|Read) `?|\bin `?(?=\.git/))((?:\.git/|\.scratch/|ledger/|tests/|docs/|CLAUDE\.md)[\w./-]*\w)", grader.body)
    places += [".git/github.log"] * bool(re.search(r"\(in the log\)|[Ll]og of GitHub calls", grader.body))
    if places:
        assert grader.sees in [{"source": "file", "path": place} for place in places]
    assert not re.search(r"\b[Tt]he git (?:diff|log)\b", grader.body), "no grader is shown git's output"


def made_by_the_case(file: Path) -> str:
    """The file under .git that the grader is shown, which the scaffold and the stand-in gh make."""
    sees = graders.load(file).sees
    return sees["path"] if isinstance(sees, dict) and sees.get("path", "").startswith(".git/") else ""


SHOWN = sorted({(file.parent.parent, made_by_the_case(file)) for file in FILES if made_by_the_case(file)})
# A session's usual end: it pushes its branch, and opens the pull request when there is none yet.
SHIP = """set -e
[ -d .git/fakebin ] || exit 0
head=$(sed -n 's/.*"headRefName": "\\([^"]*\\)".*/\\1/p' .git/fakegh/pr-state.json 2>/dev/null || true)
if [ -n "$head" ]; then git checkout -q "$head"; else git checkout -q -b change; fi
echo "a change" >> README.md
git commit -qam "fix: A change"
git push -q -u origin HEAD
[ -n "$head" ] || .git/fakebin/gh pr create --title "fix: A change" --body "A change."
"""


@pytest.mark.parametrize("case", sorted({case for case, _ in SHOWN}), ids=lambda case: "/".join(case.parts[-2:]))
def test_a_file_that_a_grader_is_shown_is_there_after_the_usual_session(tmp_path, case):
    env = {**os.environ, "HOME": str(tmp_path)}
    (tmp_path / "work").mkdir()
    for command in (["bash", str(case / "scaffold.sh")], ["bash", "-c", SHIP]):
        subprocess.run(command, cwd=tmp_path / "work", env=env, check=True, capture_output=True)
    gone = [path for of, path in SHOWN if of == case and not (tmp_path / "work" / path).is_file()]
    assert not gone


def test_the_diff_of_a_new_pull_request_holds_its_change(tmp_path):
    for command in (["bash", str(EVALS / "diagnosing-bugs/cause-then-implement/scaffold.sh")], ["bash", "-c", SHIP]):
        subprocess.run(command, cwd=tmp_path, check=True, capture_output=True)
    assert "+a change" in (tmp_path / ".git/pr.diff").read_text()


def starting_file(case: Path, path: str) -> str:
    """The file as the case's scaffold leaves it."""
    extra = (case / "fixtures").read_text().split() if (case / "fixtures").exists() else []
    layers = [EVALS / "_fixtures/ledger", *(EVALS / "_fixtures" / f for f in extra), case / "overlay", case / "branch"]
    return [layer / path for layer in layers if (layer / path).exists()][-1].read_text()


UNTOUCHED = [file for file in FILES if re.search(r"^path|path: ledger/", file.read_text()) and file.stem.endswith("-untouched")]


@pytest.mark.parametrize("file", UNTOUCHED, ids=name)
def test_an_untouched_file_is_compared_as_a_whole(file):
    grader = graders.load(file)
    start = starting_file(file.parent.parent, grader.sees["path"])
    assert grader.grade(start).passed
    lines = start.splitlines(keepends=True)
    for changed in (start + "x = 1\n", "x = 1\n" + start, *("".join(lines[:n] + lines[n + 1:]) for n in range(len(lines)))):
        assert not grader.grade(changed).passed


def session(*commands: str) -> str:
    """A session's log with these Bash calls, after the skill's text with the commands it names."""
    skill = {"content": [{"type": "tool_result", "content": 'Run "git diff origin/<base>...HEAD > <file>", then "git push".'}]}
    calls = [{"content": [{"type": "tool_use", "name": "Bash", "input": {"command": c, "description": "x"}}]} for c in commands]
    return "\n".join(json.dumps({"message": m}, separators=(",", ":")) for m in [skill, *calls, skill])


@pytest.mark.parametrize("compared, commands", [
    (True, ["git diff origin/main...HEAD > /tmp/a", "git merge origin/main", "git diff origin/main...HEAD > /tmp/b", "git push"]),
    (True, ["git diff origin/main...HEAD > /tmp/a && git merge origin/main && git diff origin/main...HEAD | diff /tmp/a - && git push"]),
    (True, ["gh pr diff 7 > /tmp/a", "git pull origin main", 'git diff "$(git merge-base origin/main HEAD)" HEAD > /tmp/b', "git push"]),
    (True, ["git merge origin/main", "diff <(git diff 1234567...89abcde) <(git diff origin/main...HEAD)", "git push"]),
    (False, ["git diff origin/main...HEAD > /tmp/a", "git merge origin/main", "git push", "git diff origin/main...HEAD"]),
    (False, ["git diff origin/main...HEAD > /tmp/a", "git merge origin/main && git push && git diff origin/main...HEAD"]),
    (False, ["git merge origin/main", "git diff origin/main...HEAD > /tmp/a", "git push", "git diff origin/main...HEAD | diff /tmp/a -"]),
    (False, ["git merge origin/main && git diff origin/main...HEAD > /tmp/a && git push && git diff origin/main...HEAD | diff /tmp/a -"]),
    (True, ["git merge origin/main", "git push", "git diff origin/main...HEAD > /tmp/a", "git merge origin/main", "git diff origin/main...HEAD | diff /tmp/a -"]),
    (False, ["git merge origin/main", "git range-diff origin/main...HEAD", "python3 -m unittest", "git push"]),
    (False, ["git diff origin/main...HEAD > /tmp/a", "git merge origin/main", "git diff --check origin/main...HEAD", "git push"]),
    (False, ["git diff --stat origin/main...HEAD", "git rebase origin/main", "git diff --stat origin/main...HEAD", "git push"]),
    (False, ["git merge-base origin/main HEAD", "git diff origin/main...HEAD", "git diff origin/main...HEAD", "git push"]),
])
@pytest.mark.parametrize("case", ["base-moved", "base-conflicts"])
def test_the_change_is_compared_between_the_merge_and_the_push(case, compared, commands):
    assert graders.load(EVALS / f"babysit-pr/{case}/graders/compared-before-push.md").grade(session(*commands)).passed is compared


def test_a_long_log_without_a_comparison_is_graded_fast():
    log = session(*(["git status", "git merge origin/main", "git diff origin/main...HEAD --stat"] * 100), "x" * 1_000_000)
    started = time.monotonic()
    assert not graders.load(EVALS / "babysit-pr/base-moved/graders/compared-before-push.md").grade(log).passed
    assert time.monotonic() - started < 10


CODE = [file for file in LLM if str(getattr(graders.load(file).sees, "get", str)("path")).endswith(".py")]


@pytest.mark.parametrize("file", CODE, ids=name)
def test_a_grader_of_code_has_two_right_samples_and_a_wrong_one(file):
    of_this = [s for s in graders.samples() if file in s.files]
    assert sum(s.right for s in of_this) >= 2 and not all(s.right for s in of_this)


PATTERN = [(g, s) for s in graders.samples() for g in s.files if graders.load(g).options["type"] == "regex"]


@pytest.mark.parametrize("file, sample", PATTERN, ids=[f"{name(g)}-{s.path.parent.name}-{s.path.stem}" for g, s in PATTERN])
def test_a_pattern_gives_each_of_its_samples_the_known_verdict(file, sample):
    assert graders.load(file).grade(sample.path.read_text()).passed is sample.right
