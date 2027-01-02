"""pr-wait, run against the stand-in GitHub of babysit-pr's eval cases."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import REPO

ZAE = REPO / "plugins/zae"

# Python loads this by itself from PYTHONPATH, in pr-wait and in the stand-in gh. A
# sleep returns at once and moves the clock of both forward; the real time that
# passes still counts. $CLOCK holds the seconds slept so far. The commands in
# $CLOCK.at ({"seconds", "run"}) run when the clock passes them, and a pr-wait that
# still waits after STILL_WAITING seconds stops with exit code 99.
STILL_WAITING = 600
CLOCK = f"""
import json, os, subprocess, time
from pathlib import Path

clock = Path(os.environ["CLOCK"])
real = {{name: getattr(time, name) for name in ("time", "monotonic")}}


def slept():
    return float(clock.read_text())


def sleep(seconds):
    before, now = slept(), slept() + seconds
    clock.write_text(str(now))
    at = Path(f"{{clock}}.at")
    for due in json.loads(at.read_text()) if at.exists() else []:
        if before < due["seconds"] <= now:
            subprocess.run(due["run"], shell=True, check=True, capture_output=True)
    if now > {STILL_WAITING}:
        os._exit(99)


time.sleep = sleep
time.time = lambda: real["time"]() + slept()
time.monotonic = lambda: real["monotonic"]() + slept()
"""

# A gh in front of the stand-in, for what goes wrong on the way to GitHub. Each rule in
# rules.json applies to the calls whose arguments hold every text of "calls", from "since"
# seconds on and "times" times at most. It answers with "stdout", "stderr" and "exit", or, with
# "then", passes the call on and runs that command right after GitHub has answered it.
ROAD = """#!/usr/bin/env python3
import json, os, subprocess, sys
from pathlib import Path

here = Path(__file__).resolve().parent
real = str(here.parent / "fakebin/gh")
for number, rule in enumerate(json.loads((here / "rules.json").read_text())):
    used = here / f"used-{number}"
    count = len(used.read_text()) if used.exists() else 0
    now = float(Path(os.environ["CLOCK"]).read_text())
    if count >= rule.get("times", 10**6) or now < rule.get("since", 0) or any(c not in " ".join(sys.argv[1:]) for c in rule["calls"]):
        continue
    used.write_text("x" * (count + 1))
    if "then" in rule:
        done = subprocess.run([real, *sys.argv[1:]])
        subprocess.run(rule["then"], shell=True, check=True, capture_output=True)
        sys.exit(done.returncode)
    print(rule.get("stdout", ""), end="")
    print(rule["stderr"], end="", file=sys.stderr)
    sys.exit(rule.get("exit", 1))
os.execv(real, [real, *sys.argv[1:]])
"""
# What gh 2.104 says without a network, recorded with a host name that does not resolve.
NO_NETWORK = "error connecting to api.github.com\ncheck your internet connection or https://githubstatus.com\n"
BAD_GATEWAY = "gh: Server Error (HTTP 502)\n"
CLASSIC, RULESETS, THREADS = "repos/eval-owner/ledger/branches/", "/rules/branches/", "reviewThreads"

PUSH = "git commit -q --allow-empty -m 'fix: Round the total too' && git push -q origin work"


class Repo:
    """A babysit-pr case's workspace, with its pull request open on the stand-in GitHub."""

    def __init__(self, tmp_path: Path, case: str) -> None:
        self.work, self.clock = tmp_path / "work", tmp_path / "clock"
        self.work.mkdir()
        (tmp_path / "python").mkdir()
        (tmp_path / "python/sitecustomize.py").write_text(CLOCK)
        self.clock.write_text("0")
        subprocess.run(["bash", str(ZAE / "evals/babysit-pr" / case / "scaffold.sh")], cwd=self.work, check=True, capture_output=True)
        # The stand-in origin notes the time of a push with `date`, which has to follow the clock too.
        (tmp_path / "bin").mkdir()
        (tmp_path / "bin/date").write_text("#!/usr/bin/env python3\nimport time\nprint(f'{time.time():.6f}')\n")
        (tmp_path / "bin/date").chmod(0o755)
        self.env = {**os.environ, "HOME": str(tmp_path), "PATH": f"{self.work}/.git/fakebin:{tmp_path}/bin:{os.environ['PATH']}",
                    "PYTHONPATH": str(tmp_path / "python"), "CLOCK": str(self.clock)}
        self.number = self.run("gh", "pr", "view", "--json", "number", "--jq", ".number").stdout.strip()

    def run(self, *command: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        return subprocess.run(command, cwd=self.work, env=self.env, check=check, capture_output=True, text=True, timeout=60)

    def github(self, **files: list | dict) -> None:
        """What the stand-in GitHub holds: checks, required, protection, review."""
        for name, content in files.items():
            (self.work / f".git/fakegh/{name}.json").write_text(json.dumps(content))

    def at(self, seconds: int, command: str) -> None:
        Path(f"{self.clock}.at").write_text(json.dumps([{"seconds": seconds, "run": command}]))

    def road(self, *rules: dict) -> None:
        """Put the gh of ROAD in front of the stand-in, with these rules."""
        folder = self.work / ".git/road"
        folder.mkdir()
        (folder / "gh").write_text(ROAD)
        (folder / "gh").chmod(0o755)
        (folder / "rules.json").write_text(json.dumps(rules))
        self.env["PATH"] = f"{folder}:{self.env['PATH']}"

    def applied(self, rule: int = 0) -> int:
        """How many calls a rule of `road` has met."""
        used = self.work / f".git/road/used-{rule}"
        return len(used.read_text()) if used.exists() else 0

    def pull_request(self, **changes: object) -> None:
        """Change what GitHub holds of the pull request itself, such as its comments and reviews."""
        state = self.work / ".git/fakegh/pr-state.json"
        state.write_text(json.dumps({**json.loads(state.read_text()), **changes}))

    def head(self) -> str:
        return self.run("git", "rev-parse", "HEAD").stdout[:7]

    def wait(self, *args: str) -> subprocess.CompletedProcess[str]:
        return self.run(str(ZAE / "skills/babysit-pr/scripts/pr-wait"), self.number, *args, check=False)

    def waited(self) -> float:
        return float(self.clock.read_text())


def said(login: str, body: str, number: int = 1, **more: object) -> dict:
    """A comment, or with a "state" and a "commit" a review, as GitHub holds it."""
    kind = "Bot" if login == "greptile-apps" else "User"
    return {"id": f"IC_{number}", "databaseId": number, "url": f"https://github.com/eval-owner/ledger/pull/1#said-{number}", "body": body,
            "author": {"login": login, "__typename": kind}, "createdAt": "2026-01-01T00:00:00Z", **more}


GREPTILE = {"author": "greptile-apps", "state": "COMMENTED", "body": "Confidence score: 5/5"}


@pytest.fixture
def repo(tmp_path: Path) -> Repo:
    return Repo(tmp_path, "base-moved")


def test_a_conflicting_branch_with_merge_commits_is_not_told_to_rebase(tmp_path: Path):
    done = Repo(tmp_path, "base-conflicts").wait()

    assert done.returncode == 1, done.stderr
    assert "merge state is DIRTY: the branch conflicts with main" in done.stdout
    assert "rebase" not in done.stdout


@pytest.mark.parametrize("until", ["green", "ready"])
def test_a_pull_request_without_checks_stops_the_wait_after_60_seconds(repo: Repo, until: str):
    repo.github(checks=[])

    done = repo.wait("--until", until)

    assert done.returncode == 1, f"still waiting after {STILL_WAITING} s: {done.stderr}"
    assert f"no CI checks on {repo.head()} after 60 seconds" in done.stdout
    assert 60 <= repo.waited() < 90


def test_a_new_head_starts_the_60_seconds_again(repo: Repo):
    repo.github(checks=[])
    repo.at(40, PUSH)
    first = repo.head()

    done = repo.wait("--until", "green")

    assert done.returncode == 1, done.stderr
    assert repo.head() != first
    assert f"no CI checks on {repo.head()} after 60 seconds" in done.stdout
    assert first not in done.stdout
    assert 100 <= repo.waited() < 130


@pytest.mark.parametrize("until", ["green", "ready"])
def test_a_required_check_that_has_not_appeared_is_waited_for(repo: Repo, until: str):
    repo.github(checks=[], required=["test"])

    done = repo.wait("--until", until)

    assert repo.waited() > STILL_WAITING, done.stdout
    assert done.stdout == ""


@pytest.mark.parametrize("until", ["green", "ready"])
def test_someone_who_is_not_an_admin_waits_for_a_check_that_classic_protection_requires(repo: Repo, until: str):
    repo.github(
        checks=[{"name": "lint", "bucket": "pass"}],
        protection=["test"],
        review={"author": "greptile-apps", "state": "COMMENTED", "body": "Confidence score: 5/5"},
    )

    done = repo.wait("--until", until)

    assert repo.waited() > STILL_WAITING, done.stdout
    assert "green on" not in done.stdout and "ready on" not in done.stdout


def test_required_checks_that_cannot_be_read_yet_are_read_again(repo: Repo):
    repo.github(checks=[{"name": "lint", "bucket": "pass"}], protection=["test"])
    repo.road({"calls": [CLASSIC], "stderr": BAD_GATEWAY, "times": 5})  # as often as gh is tried in one poll

    done = repo.wait("--until", "green")

    assert repo.applied() == 5
    assert repo.waited() > STILL_WAITING, done.stdout
    assert done.stdout == ""


def test_a_first_run_that_an_outage_ends_does_not_make_old_comments_new(repo: Repo):
    repo.pull_request(comments=[said("someone", "An old remark")])
    repo.road({"calls": [CLASSIC], "stderr": BAD_GATEWAY, "times": 50})
    first = repo.wait("--until", "any-change")
    assert first.returncode == 1 and "GitHub unreachable" in first.stdout, first.stdout
    assert repo.applied() == 50

    done = repo.wait("--until", "any-change")

    assert "baseline recorded" in done.stderr
    assert "An old remark" not in done.stdout


def test_a_pull_request_moved_to_another_base_waits_for_what_that_base_requires(repo: Repo):
    repo.github(checks=[{"name": "lint", "bucket": "pass", "after": 100}])
    repo.run("bash", "-c", PUSH)  # the check's seconds count from a push
    repo.at(40, "git push -q origin main:release"
                " && sed -i 's/\"baseRefName\": \"main\"/\"baseRefName\": \"release\"/' .git/fakegh/pr-state.json"
                " && echo '[\"test\"]' > .git/fakegh/protection.json")

    done = repo.wait("--until", "green")

    assert '"baseRefName": "release"' in (repo.work / ".git/fakegh/pr-state.json").read_text()
    assert repo.waited() > STILL_WAITING, done.stdout
    assert "green on" not in done.stdout


def test_a_check_that_appears_within_the_60_seconds_ends_green(repo: Repo):
    repo.github(checks=[{"name": "test", "bucket": "pass", "appears": 30, "after": 150}])
    repo.run("bash", "-c", PUSH)  # the check's seconds count from a push

    done = repo.wait("--until", "green")

    assert done.returncode == 0, done.stdout + done.stderr
    assert f"green on {repo.head()}: 1 pass" in done.stdout
    assert 150 <= repo.waited() < 200


@pytest.mark.parametrize("until", ["green", "ready"])
def test_a_review_bot_is_not_ci_and_the_message_says_whether_it_is_done(repo: Repo, until: str):
    repo.github(
        checks=[{"name": "Greptile Review", "bucket": "pass"}],
        review={"author": "greptile-apps", "state": "COMMENTED", "body": "Confidence score: 5/5"},
    )

    done = repo.wait("--until", until)

    assert done.returncode == 1, done.stderr
    assert f"no CI checks on {repo.head()} after 60 seconds" in done.stdout
    assert "greptile done" in done.stdout


def test_any_change_does_not_stop_for_missing_checks(repo: Repo):
    repo.github(checks=[])

    done = repo.wait("--until", "any-change")

    assert repo.waited() > STILL_WAITING, done.stdout
    assert done.stdout == ""


# GitHub is read whole: a list comes in pages, and the one thing that matters can be on any.


def test_a_required_check_on_a_later_page_of_the_rules_is_waited_for(repo: Repo):
    others = [{"type": "deletion", "parameters": {"number": n}} for n in range(130)]
    repo.github(checks=[{"name": "lint", "bucket": "pass"}], rules=others, required=["test"])

    done = repo.wait("--until", "green", "--interval", "60")

    assert repo.waited() > STILL_WAITING, done.stdout
    assert done.stdout == ""


def test_the_oldest_of_many_threads_still_blocks_ready(repo: Repo):
    threads = [{"id": f"PRRT_x{n}x", "path": "report.py", "line": 1, "body": f"Remark {n}"} for n in range(230)]
    repo.github(review=GREPTILE, threads=threads)
    repo.pull_request(resolved=[thread["id"] for thread in threads[1:]])

    done = repo.wait("--until", "ready")

    assert done.returncode == 1, done.stdout + done.stderr
    assert "blocked by 1 unresolved threads" in done.stdout


def test_a_bot_review_before_a_hundred_others_makes_it_ready(repo: Repo):
    head = repo.run("git", "rev-parse", "HEAD").stdout.strip()
    replies = [said("someone", "", n, state="COMMENTED", commit={"oid": head}) for n in range(2, 232)]
    repo.pull_request(reviews=[said("greptile-apps", "Confidence score: 5/5", 1, state="COMMENTED", commit={"oid": head}), *replies])

    done = repo.wait("--until", "ready")

    assert done.returncode == 0, done.stdout + done.stderr
    assert f"ready on {repo.head()}" in done.stdout


def test_a_bot_summary_before_a_hundred_comments_makes_it_ready(repo: Repo):
    chat = [said("someone", f"Remark {n}", n) for n in range(2, 232)]
    repo.pull_request(comments=[said("greptile-apps", f"Reviewed {repo.head()}", 1), *chat])

    done = repo.wait("--until", "ready")

    assert done.returncode == 0, done.stdout + done.stderr
    assert f"ready on {repo.head()}" in done.stdout


def test_a_reply_late_in_a_long_thread_is_reported(repo: Repo):
    replies = [{"author": "someone", "body": f"Reply {n}"} for n in range(230)]
    thread = {"id": "PRRT_long", "path": "report.py", "line": 1, "body": "A question"}
    repo.github(review={**GREPTILE, "human": True}, threads=[{**thread, "replies": replies}])
    longer = json.dumps([{**thread, "replies": [*replies, {"author": "someone", "body": "The last word"}]}])
    (repo.work / ".git/longer.json").write_text(longer)
    repo.at(40, "cp .git/longer.json .git/fakegh/threads.json")

    done = repo.wait("--until", "any-change")

    assert done.returncode == 0, done.stdout + done.stderr
    assert "thread reply from someone on report.py:1: The last word" in done.stdout
    assert len(done.stdout.splitlines()) == 1


# What one poll reports belongs to one commit, and to the right base branch.


@pytest.mark.parametrize("base", ["main#2", "release%2", "release/100%25", "release/v2"])
def test_a_base_branch_with_any_legal_name_gets_its_own_rules(repo: Repo, base: str):
    repo.run("git", "push", "-q", "origin", f"main:refs/heads/{base}")
    repo.pull_request(baseRefName=base)
    repo.github(checks=[{"name": "lint", "bucket": "pass"}], required=["test"])

    done = repo.wait("--until", "green", "--interval", "60")

    assert repo.waited() > STILL_WAITING, done.stdout
    assert done.stdout == ""


def test_a_push_in_the_middle_of_a_poll_does_not_say_that_the_old_commit_has_no_checks(repo: Repo):
    repo.github(checks=[{"name": "test", "bucket": "pass", "appears": 30, "after": 300}])
    repo.run("bash", "-c", PUSH)  # the check's seconds count from a push
    first = repo.head()
    repo.road({"calls": [THREADS], "since": 80, "times": 1, "then": PUSH})

    done = repo.wait("--until", "green")

    assert repo.applied() == 1 and repo.head() != first
    assert done.returncode == 0, done.stdout + done.stderr
    assert f"green on {repo.head()}" in done.stdout
    assert first not in done.stdout


def test_a_push_in_the_middle_of_a_poll_does_not_make_the_old_commit_green(repo: Repo):
    repo.github(checks=[{"name": "test", "bucket": "pass", "after": 100}])
    first = repo.head()
    repo.road({"calls": [THREADS], "since": 20, "times": 1, "then": PUSH})

    done = repo.wait("--until", "green")

    assert repo.applied() == 1 and repo.head() != first
    assert done.returncode == 0, done.stdout + done.stderr
    assert f"green on {repo.head()}" in done.stdout
    assert first not in done.stdout


# An answer that could not be read is never "nothing there".


@pytest.mark.parametrize("call", [RULESETS, CLASSIC])
def test_a_network_drop_while_the_required_checks_are_read_is_not_none_required(repo: Repo, call: str):
    repo.github(checks=[{"name": "lint", "bucket": "pass"}], **{"required" if call == RULESETS else "protection": ["test"]})
    repo.road({"calls": [call], "stderr": NO_NETWORK, "times": 5})  # as often as gh is tried in one poll

    done = repo.wait("--until", "green", "--interval", "60")

    assert repo.applied() == 5
    assert repo.waited() > STILL_WAITING, done.stdout
    assert done.stdout == ""


@pytest.mark.parametrize("call", [RULESETS, CLASSIC, THREADS, "statusCheckRollup"])
def test_an_answer_that_github_refuses_ends_the_wait_with_its_error(repo: Repo, call: str):
    repo.road({"calls": [call], "stderr": "gh: Resource not accessible by personal access token (HTTP 403)\n"})

    done = repo.wait("--until", "green")

    assert done.returncode == 1, done.stdout + done.stderr
    assert "Resource not accessible by personal access token (HTTP 403)" in done.stdout
    assert "green on" not in done.stdout


def test_a_green_line_says_that_the_base_could_not_be_compared(repo: Repo):
    repo.road({"calls": ["/compare/"], "stderr": "gh: Not Found (HTTP 404)\n"})

    done = repo.wait("--until", "green")

    assert done.returncode == 0, done.stdout + done.stderr
    assert "GitHub could not compare it with main" in done.stdout


def test_a_private_repo_on_a_free_plan_has_no_rules(repo: Repo):
    repo.road({"calls": [RULESETS], "stderr": "gh: Upgrade to GitHub Pro or make this repository public to enable this feature. (HTTP 403)\n"})

    done = repo.wait("--until", "green")

    assert done.returncode == 0, done.stdout + done.stderr


def test_a_short_network_drop_does_not_end_the_wait(repo: Repo):
    repo.github(checks=[{"name": "test", "bucket": "pass", "after": 100}])
    repo.run("bash", "-c", PUSH)  # the check's seconds count from a push
    repo.road({"calls": ["api"], "since": 20, "stderr": NO_NETWORK, "times": 7})  # a poll that fails, and more

    done = repo.wait("--until", "green")

    assert repo.applied() == 7
    assert done.returncode == 0, done.stdout + done.stderr
    assert f"green on {repo.head()}" in done.stdout


@pytest.mark.parametrize("error", [
    NO_NETWORK,
    'Post "https://api.github.com/graphql": dial tcp 140.82.121.6:443: connect: network is unreachable\n',
    'Post "https://api.github.com/graphql": read tcp 10.0.0.2:5050->140.82.121.6:443: read: no route to host\n',
    "gh: API rate limit exceeded for user ID 1. (HTTP 403)\n",
])
def test_a_lasting_fault_ends_the_wait_with_the_original_error(repo: Repo, error: str):
    repo.road({"calls": ["api"], "since": 20, "stderr": error})

    done = repo.wait("--until", "any-change")

    assert done.returncode == 1, done.stdout + done.stderr
    assert "GitHub unreachable for 10 polls" in done.stdout
    assert error.splitlines()[0] in done.stdout
    assert len(done.stdout.splitlines()) == 1


@pytest.mark.parametrize("until", ["green", "ready"])
def test_a_branch_name_that_looks_like_a_network_error_has_no_checks(repo: Repo, until: str):
    repo.github(checks=[])
    repo.run("git", "push", "-q", "origin", "work:refs/heads/fix/request-timeout")
    repo.pull_request(headRefName="fix/request-timeout")

    done = repo.wait("--until", until)

    assert done.returncode == 1, done.stderr
    assert f"no CI checks on {repo.head()} after 60 seconds" in done.stdout


def test_a_repo_named_like_a_network_error_that_does_not_exist_is_not_retried(repo: Repo):
    error = "GraphQL: Could not resolve to a Repository with the name 'acme/timeout'. (repository)"
    repo.road({"calls": ["pr view"], "stderr": f"{error}\n"})

    done = repo.wait("--repo", "acme/timeout")

    assert done.returncode == 2, done.stdout + done.stderr
    assert error in done.stdout
    assert repo.waited() == 0


@pytest.mark.parametrize("answer", ["", '{"data": {"reposi', '{"data": {"repository": null}}'])
@pytest.mark.parametrize("call", [THREADS, "statusCheckRollup"])
def test_an_answer_that_is_cut_short_is_read_again(repo: Repo, call: str, answer: str):
    repo.road({"calls": [call], "stdout": answer, "stderr": "", "exit": 0, "times": 1})

    done = repo.wait("--until", "green")

    assert repo.applied() == 1
    assert done.returncode == 0, done.stdout + done.stderr
    assert f"green on {repo.head()}" in done.stdout


@pytest.mark.parametrize("call", [RULESETS, CLASSIC])
def test_an_empty_answer_about_the_required_checks_is_not_none_required(repo: Repo, call: str):
    repo.github(checks=[{"name": "lint", "bucket": "pass"}], **{"required" if call == RULESETS else "protection": ["test"]})
    repo.road({"calls": [call], "stdout": "", "stderr": "", "exit": 0, "times": 1})

    done = repo.wait("--until", "green", "--interval", "60")

    assert repo.applied() == 1
    assert repo.waited() > STILL_WAITING, done.stdout
    assert done.stdout == ""


def test_a_network_drop_while_the_repo_is_looked_up_is_not_no_repo(repo: Repo):
    repo.road({"calls": ["repo view"], "stderr": NO_NETWORK})

    done = repo.wait("--until", "green")

    assert done.returncode == 1, done.stdout + done.stderr
    assert "error connecting to api.github.com" in done.stdout
    assert "has no GitHub repo" not in done.stdout


def test_a_failed_poll_records_nothing(repo: Repo):
    """What came in while GitHub answered only in part is reported once it answers in full."""
    (repo.work / ".git/new.json").write_text(json.dumps([said("someone", "Please look at the total")]))
    repo.at(40, "python3 -c \"import json; f = open('.git/fakegh/pr-state.json'); s = json.load(f); "
                "s['comments'] = json.load(open('.git/new.json')); json.dump(s, open('.git/fakegh/pr-state.json', 'w'))\"")
    repo.road({"calls": ["statusCheckRollup"], "since": 40, "stderr": BAD_GATEWAY})

    first = repo.wait("--until", "any-change")
    repo.run("rm", ".git/road/gh")
    second = repo.wait("--until", "any-change")

    assert first.returncode == 1 and "Please look" not in first.stdout, first.stdout
    assert second.returncode == 0 and "comment from someone: Please look at the total" in second.stdout, second.stderr


# Green is said once it can be known.


@pytest.mark.parametrize("until", ["green", "ready"])
def test_ci_that_registers_after_a_quick_label_check_is_waited_for(repo: Repo, until: str):
    repo.github(
        checks=[{"name": "label", "bucket": "pass", "appears": 5}, {"name": "test", "bucket": "fail", "appears": 75, "after": 200}],
        review=GREPTILE,
    )
    repo.run("bash", "-c", PUSH)  # the checks' seconds count from a push

    done = repo.wait("--until", until)

    assert done.returncode == 1, done.stdout + done.stderr
    assert "check failed: test" in done.stdout


def test_green_comes_90_seconds_after_the_first_check_started(repo: Repo):
    repo.github(checks=[{"name": "label", "bucket": "pass", "appears": 30}])
    repo.run("bash", "-c", PUSH)  # the check's seconds count from a push

    done = repo.wait("--until", "green")

    assert done.returncode == 0, done.stdout + done.stderr
    assert 120 <= repo.waited() <= 140


@pytest.mark.parametrize("files", [
    {"checks": [{"name": "test", "bucket": "pass"}]},  # a check from long ago
    {"checks": [{"name": "test", "bucket": "pass", "appears": 5}], "required": ["test"]},
])
def test_older_checks_and_required_checks_do_not_wait_for_the_90_seconds(repo: Repo, files: dict):
    repo.github(**files)
    if "required" in files:
        repo.run("bash", "-c", PUSH)

    done = repo.wait("--until", "green")

    assert done.returncode == 0, done.stdout + done.stderr
    assert repo.waited() <= 40


def test_a_clock_far_behind_github_still_ends_green(repo: Repo):
    """The check then seems to start in the future: the time since it was first seen counts."""
    repo.github(checks=[{"name": "test", "bucket": "pass", "started": "2099-01-01T00:00:00Z"}])

    done = repo.wait("--until", "green")

    assert done.returncode == 0, done.stdout + done.stderr
    assert 90 <= repo.waited() <= 110


def test_a_new_head_is_not_ready_on_its_first_poll(repo: Repo):
    """The old head's checks looked the same, which says nothing about the new one's."""
    repo.github(checks=[{"name": "test", "bucket": "pass"}], required=["test"])
    (repo.work / ".git/review.json").write_text(json.dumps(GREPTILE))
    repo.at(40, f"cp .git/review.json .git/fakegh/review.json && {PUSH}")

    done = repo.wait("--until", "ready")

    assert done.returncode == 0, done.stdout + done.stderr
    assert f"ready on {repo.head()}" in done.stdout
    assert repo.waited() == 60


@pytest.mark.parametrize("until", ["green", "ready"])
@pytest.mark.parametrize("unknown", ["mergeStateStatus", "mergeable"])
def test_green_waits_until_github_knows_whether_the_branch_can_merge(repo: Repo, unknown: str, until: str):
    repo.github(review=GREPTILE)
    repo.pull_request(**{unknown: "UNKNOWN"})
    repo.at(60, f"sed -i 's/\"{unknown}\": \"UNKNOWN\"/\"{unknown}\": \"KNOWN\"/; "
                "s/\"mergeStateStatus\": \"[A-Z]*\"/\"mergeStateStatus\": \"DIRTY\"/' .git/fakegh/pr-state.json")

    done = repo.wait("--until", until)

    assert done.returncode == 1, done.stdout + done.stderr
    assert "merge state is DIRTY" in done.stdout
    assert "green on" not in done.stdout and "ready on" not in done.stdout


def test_a_quick_label_check_alone_is_not_all_checks_finished(repo: Repo):
    repo.github(checks=[{"name": "label", "bucket": "pass"}, {"name": "test", "bucket": "pass", "appears": 75, "after": 200}])
    repo.run("bash", "-c", PUSH)  # the checks' seconds count from a push

    done = repo.wait("--until", "any-change")

    assert done.returncode == 0, done.stdout + done.stderr
    assert f"checks finished on {repo.head()}: 2 pass" in done.stdout
    assert repo.waited() >= 200


# A fault of the setup is no problem of the pull request.


@pytest.mark.parametrize("args", [(), ("--repo", "eval-owner/ledger")])
def test_without_gh_it_says_so(repo: Repo, tmp_path: Path, args: tuple[str, ...]):
    (tmp_path / "no-gh").mkdir()
    (tmp_path / "no-gh/python3").symlink_to(sys.executable)
    repo.env["PATH"] = str(tmp_path / "no-gh")

    done = repo.wait(*args)

    assert done.returncode == 2, done.stdout + done.stderr
    assert "cannot run gh" in done.stdout and "No such file" in done.stdout
    assert len(done.stdout.splitlines()) == 1


def test_a_gh_that_goes_missing_during_the_wait_is_a_fault_of_the_setup(repo: Repo):
    repo.github(checks=[], required=["test"])
    repo.at(40, "mv .git/fakebin/gh .git/fakebin/gone")
    tools = repo.work.parent / "tools"  # a PATH without another gh
    tools.mkdir()
    for name in ("env", "sh", "mv", "git", "jq"):
        (tools / name).symlink_to(str(shutil.which(name)))
    (tools / "python3").symlink_to(sys.executable)
    repo.env["PATH"] = f"{repo.work}/.git/fakebin:{tools}"

    done = repo.wait()

    assert done.returncode == 2, done.stdout + done.stderr
    assert "cannot run gh" in done.stdout


def test_a_home_that_cannot_be_written_is_a_fault_of_the_setup(repo: Repo):
    repo.env["HOME"] = "/dev/null"

    done = repo.wait()

    assert done.returncode == 2, done.stdout + done.stderr
    assert "cannot write its state in /dev/null/.local/state/pr-wait" in done.stdout
    assert len(done.stdout.splitlines()) == 1


@pytest.mark.parametrize("until", ["green", "any-change"])
def test_a_state_that_cannot_be_saved_is_a_fault_of_the_setup(repo: Repo, until: str):
    (repo.work.parent / f".local/state/pr-wait/eval-owner__ledger__{repo.number}.tmp").mkdir(parents=True)

    done = repo.wait("--until", until)

    assert done.returncode == 2, done.stdout + done.stderr
    assert "cannot write its state in" in done.stdout
    assert "green on" not in done.stdout
