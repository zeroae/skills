"""pr-wait, run against the stand-in GitHub of babysit-pr's eval cases."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import REPO

ZAE = REPO / "plugins/zae"
sys.path.insert(0, str(ZAE / "evals"))

import graders  # noqa: E402

# Python loads this by itself from PYTHONPATH, in pr-wait and in the stand-in gh. A
# sleep returns at once and moves the clock of both forward; the real time that
# passes still counts. $CLOCK holds the seconds slept so far. The commands in
# $CLOCK.at ({"seconds", "run"}) run when the clock passes them, and a pr-wait that
# still waits STILL_WAITING seconds after it started stops with exit code 99.
STILL_WAITING = 2700
MINUTE = 60
# For a long wait, where a poll every 20 seconds only costs time.
SLOWLY = ("--interval", "120")
CLOCK = f"""
import json, os, subprocess, time
from pathlib import Path

clock = Path(os.environ["CLOCK"])
real = {{name: getattr(time, name) for name in ("time", "monotonic")}}


def slept():
    return float(clock.read_text())


started = slept()


def sleep(seconds):
    before, now = slept(), slept() + seconds
    clock.write_text(str(now))
    at = Path(f"{{clock}}.at")
    for due in json.loads(at.read_text()) if at.exists() else []:
        if before < due["seconds"] <= now:
            subprocess.run(due["run"], shell=True, check=True, capture_output=True)
    if now - started > {STILL_WAITING}:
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
        if not (self.work / ".git/fakegh/pr-state.json").exists():  # the session of this case opens it
            self.run("bash", "-c", "git checkout -qb work && git commit -q --allow-empty -m 'feat: Work' && git push -q origin work && gh pr create --title Work")
        self.number = self.run("gh", "pr", "view", "--json", "number", "--jq", ".number").stdout.strip()

    def run(self, *command: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        return subprocess.run(command, cwd=self.work, env=self.env, check=check, capture_output=True, text=True, timeout=60)

    def github(self, **files: list | dict) -> None:
        """What the stand-in GitHub holds: checks, required, protection, review, threads."""
        for name, content in files.items():
            (self.work / f".git/fakegh/{name}.json").write_text(json.dumps(content))

    def at(self, seconds: int, command: str) -> None:
        at = Path(f"{self.clock}.at")
        before = json.loads(at.read_text()) if at.exists() else []
        at.write_text(json.dumps([*before, {"seconds": seconds, "run": command}]))

    def github_at(self, seconds: int, **files: list | dict) -> None:
        """What the stand-in GitHub holds from then on."""
        for name, content in files.items():
            later = self.work / f".git/{name}-{seconds}.json"
            later.write_text(json.dumps(content))
            self.at(seconds, f"cp {later} .git/fakegh/{name}.json")

    def pull_request_at(self, seconds: int, **changes: object) -> None:
        """`pull_request`, from then on."""
        later = self.work / f".git/pr-{seconds}.json"
        later.write_text(json.dumps(changes))
        self.at(seconds, "python3 -c \"import json; p = '.git/fakegh/pr-state.json'; s = json.load(open(p)); "
                         f"s.update(json.load(open('{later}'))); json.dump(s, open(p, 'w'))\"")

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
    kind = "Bot" if login in ("greptile-apps", "macroscopeapp") else "User"
    return {"id": f"IC_{number}", "databaseId": number, "url": f"https://github.com/eval-owner/ledger/pull/1#said-{number}", "body": body,
            "author": {"login": login, "__typename": kind}, "createdAt": "2026-01-01T00:00:00Z", **more}


def assert_never_appeared(repo: Repo, done: subprocess.CompletedProcess[str], check: str = "test") -> None:
    """The wait ended because this required check was not there, and nothing else was said."""
    assert done.returncode == 1, done.stdout + done.stderr
    assert f"required check never appeared on {repo.head()}: {check}," in done.stdout
    assert "green on" not in done.stdout and "ready on" not in done.stdout
    assert len(done.stdout.splitlines()) == 1


GREPTILE = {"author": "greptile-apps", "state": "COMMENTED", "body": "Confidence score: 5/5"}


def greptile_summary(commit: str) -> str:
    """Greptile's own comment on a pull request, which it edits for each review (raycast/extensions#36077)."""
    return ('<!-- greptile_summary -->\n\n<h2>Confidence Score: 5/5</h2>\n\n<h3>Summary</h3>\n\nThe report rounds the total.\n\n'
            f'<sub>Reviews (1) · Last reviewed commit: ["fix: Round"](https://github.com/eval-owner/ledger/commit/{commit}) · '
            '[Reviewed by Greptile v6](https://www.greptile.com/?utm_source=greptile_review)</sub>')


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
def test_a_required_check_that_never_appears_ends_the_wait_after_15_minutes(repo: Repo, until: str):
    repo.github(checks=[], required=["test"])

    done = repo.wait("--until", until)

    assert_never_appeared(repo, done)
    assert 15 * MINUTE <= repo.waited() <= 16 * MINUTE


@pytest.mark.parametrize("until", ["green", "ready"])
def test_someone_who_is_not_an_admin_waits_for_a_check_that_classic_protection_requires(repo: Repo, until: str):
    repo.github(
        checks=[{"name": "lint", "bucket": "pass"}],
        protection=["test"],
        review={"author": "greptile-apps", "state": "COMMENTED", "body": "Confidence score: 5/5"},
    )

    done = repo.wait("--until", until, *SLOWLY)

    assert_never_appeared(repo, done)


def test_required_checks_that_cannot_be_read_yet_are_read_again(repo: Repo):
    repo.github(checks=[{"name": "lint", "bucket": "pass"}], protection=["test"])
    repo.road({"calls": [CLASSIC], "stderr": BAD_GATEWAY, "times": 5})  # as often as gh is tried in one poll

    done = repo.wait("--until", "green", *SLOWLY)

    assert repo.applied() == 5
    assert_never_appeared(repo, done)


def test_a_first_run_that_an_outage_ends_does_not_make_old_comments_new(repo: Repo):
    repo.pull_request(comments=[said("someone", "An old remark")])
    repo.road({"calls": [CLASSIC], "stderr": BAD_GATEWAY, "times": 50})
    first = repo.wait("--until", "any-change")
    assert first.returncode == 1 and "GitHub unreachable" in first.stdout, first.stdout
    assert repo.applied() == 50

    done = repo.wait("--until", "any-change", "--interval", "300")

    assert "baseline recorded" in done.stderr
    assert "An old remark" not in done.stdout


def test_a_pull_request_moved_to_another_base_waits_for_what_that_base_requires(repo: Repo):
    repo.github(checks=[{"name": "lint", "bucket": "pass", "after": 100}])
    repo.run("bash", "-c", PUSH)  # the check's seconds count from a push
    repo.at(40, "git push -q origin main:release"
                " && sed -i 's/\"baseRefName\": \"main\"/\"baseRefName\": \"release\"/' .git/fakegh/pr-state.json"
                " && echo '[\"test\"]' > .git/fakegh/protection.json")

    done = repo.wait("--until", "green", "--interval", "60")

    assert '"baseRefName": "release"' in (repo.work / ".git/fakegh/pr-state.json").read_text()
    assert_never_appeared(repo, done)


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

    done = repo.wait("--until", "any-change", *SLOWLY)

    assert repo.waited() > STILL_WAITING, done.stdout
    assert done.stdout == ""


# No wait is endless and silent.


def test_a_required_check_that_starts_after_a_long_build_is_not_called_missing(repo: Repo):
    repo.github(
        checks=[{"name": "build", "bucket": "pass", "after": 25 * MINUTE}, {"name": "test", "bucket": "pass", "appears": 30 * MINUTE}],
        required=["test"],
    )
    repo.run("bash", "-c", PUSH)  # the checks' seconds count from a push

    done = repo.wait("--until", "green", *SLOWLY)

    assert done.returncode == 0, done.stdout + done.stderr
    assert repo.waited() >= 30 * MINUTE


def test_the_15_minutes_start_when_nothing_else_is_running(repo: Repo):
    repo.github(checks=[{"name": "build", "bucket": "pass", "after": 20 * MINUTE}], required=["build", "test"])
    repo.run("bash", "-c", PUSH)  # the check's seconds count from a push

    done = repo.wait("--until", "green", "--interval", "60")

    assert_never_appeared(repo, done)
    assert 35 * MINUTE <= repo.waited() <= 37 * MINUTE


def test_the_15_minutes_start_again_for_a_new_head(repo: Repo):
    repo.github(checks=[], required=["test"])
    repo.at(10 * MINUTE, PUSH)

    done = repo.wait("--until", "green", "--interval", "60")

    assert_never_appeared(repo, done)
    assert 25 * MINUTE <= repo.waited() <= 27 * MINUTE


def test_any_change_says_that_a_required_check_has_not_appeared_and_goes_on(repo: Repo):
    repo.github(checks=[], required=["test"])

    done = repo.wait("--until", "any-change", *SLOWLY)

    assert repo.waited() > STILL_WAITING, done.stdout
    assert done.stdout.count("required check has not appeared") == 1 and ": test" in done.stdout
    assert len(done.stdout.splitlines()) == 1


@pytest.mark.parametrize("until", ["green", "ready", "any-change"])
def test_a_running_check_gets_one_line_after_30_minutes_and_is_still_waited_for(repo: Repo, until: str):
    repo.github(checks=[{"name": "test", "bucket": "pass", "after": 40 * MINUTE}], review=GREPTILE)
    repo.run("bash", "-c", PUSH)  # the check's seconds count from a push

    done = repo.wait("--until", until, *SLOWLY)

    assert done.returncode == 0, done.stdout + done.stderr
    assert repo.waited() >= 40 * MINUTE
    first, last = done.stdout.splitlines()
    assert f"still running on {repo.head()} after 30 minutes: test https://" in first
    assert " on " + repo.head() in last and "1 pass" in last


def test_a_check_that_runs_for_less_than_30_minutes_gets_no_line(repo: Repo):
    repo.github(checks=[{"name": "test", "bucket": "pass", "after": 28 * MINUTE}])
    repo.run("bash", "-c", PUSH)  # the check's seconds count from a push

    done = repo.wait("--until", "green", *SLOWLY)

    assert done.returncode == 0, done.stdout + done.stderr
    assert len(done.stdout.splitlines()) == 1


def test_a_check_that_ran_long_before_the_watcher_started_is_named_once(repo: Repo):
    repo.github(checks=[{"name": "test", "bucket": "pass", "after": 32 * MINUTE}])
    repo.run("bash", "-c", PUSH)  # the check's seconds count from a push
    repo.clock.write_text(str(31 * MINUTE))
    repo.pull_request_at(31 * MINUTE + 30, comments=[said("someone", "A remark")])

    first = repo.wait("--until", "any-change")
    second = repo.wait("--until", "green")

    assert f"still running on {repo.head()} after 30 minutes: test" in first.stdout
    assert second.returncode == 0 and "still running" not in second.stdout, second.stdout


def test_a_check_that_stays_queued_is_named_too(repo: Repo):
    repo.github(checks=[{"name": "test", "bucket": "pending", "started": None}])

    done = repo.wait("--until", "green", *SLOWLY)

    assert repo.waited() > STILL_WAITING, done.stdout
    assert done.stdout.count(f"still running on {repo.head()} after 30 minutes: test") == 1
    assert len(done.stdout.splitlines()) == 1


@pytest.mark.parametrize("until", ["green", "ready"])
def test_a_merge_state_that_stays_unknown_is_said_after_30_minutes(repo: Repo, until: str):
    repo.github(review=GREPTILE)
    repo.pull_request(mergeStateStatus="UNKNOWN")

    done = repo.wait("--until", until, *SLOWLY)

    assert repo.waited() > STILL_WAITING, done.stdout
    assert done.stdout.count("GitHub has not worked out whether") == 1
    assert len(done.stdout.splitlines()) == 1


# GitHub is read whole: a list comes in pages, and the one thing that matters can be on any.


def test_a_required_check_on_a_later_page_of_the_rules_is_waited_for(repo: Repo):
    others = [{"type": "deletion", "parameters": {"number": n}} for n in range(130)]
    repo.github(checks=[{"name": "lint", "bucket": "pass"}], rules=others, required=["test"])

    done = repo.wait("--until", "green", *SLOWLY)

    assert_never_appeared(repo, done)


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
    repo.pull_request(comments=[said("greptile-apps", greptile_summary(repo.run("git", "rev-parse", "HEAD").stdout.strip()), 1), *chat])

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

    done = repo.wait("--until", "green", *SLOWLY)

    assert_never_appeared(repo, done)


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


def test_a_check_that_becomes_required_during_the_wait_is_waited_for(repo: Repo):
    repo.github(checks=[{"name": "lint", "bucket": "pass", "after": 100}], required=["lint"])
    repo.run("bash", "-c", PUSH)  # the check's seconds count from a push
    repo.github_at(40, required=["lint", "test"])

    done = repo.wait("--until", "green", *SLOWLY)

    assert_never_appeared(repo, done)


# An answer that could not be read is never "nothing there".


@pytest.mark.parametrize("call", [RULESETS, CLASSIC])
def test_a_network_drop_while_the_required_checks_are_read_is_not_none_required(repo: Repo, call: str):
    repo.github(checks=[{"name": "lint", "bucket": "pass"}], **{"required" if call == RULESETS else "protection": ["test"]})
    repo.road({"calls": [call], "stderr": NO_NETWORK, "times": 5})  # as often as gh is tried in one poll

    done = repo.wait("--until", "green", *SLOWLY)

    assert repo.applied() == 5
    assert_never_appeared(repo, done)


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

    done = repo.wait("--until", "green", *SLOWLY)

    assert repo.applied() == 1
    assert_never_appeared(repo, done)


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


@pytest.mark.parametrize("args", [("--until", "bad"), ("--interval", "soon"), ("--unknown",)])
def test_a_wrong_option_says_so(repo: Repo, args: tuple[str, ...]):
    done = repo.wait(*args)

    assert done.returncode == 2
    assert args[-1] in done.stdout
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


# Every event is reported once, also across restarts.

RUN = "https://github.com/eval-owner/ledger/actions/runs/"


def ran(name: str = "test", bucket: str = "pass", run: int = 1, **more: object) -> dict:
    """A check as its run number `run` left it: a re-run has a page and times of its own."""
    started = None if bucket == "pending" else f"2026-01-01T0{run}:00:00Z"
    return {"name": name, "bucket": bucket, "link": f"{RUN}{run}", "started": started, "ended": f"2026-01-01T0{run}:30:00Z", **more}


def state_file(repo: Repo) -> Path:
    return repo.work.parent / f".local/state/pr-wait/eval-owner__ledger__{repo.number}.json"


@pytest.mark.parametrize("before", ["fail", "pass"])
def test_the_second_finish_after_a_re_run_is_reported(repo: Repo, before: str):
    repo.github(checks=[ran(bucket="pending")])
    repo.github_at(40, checks=[ran(bucket=before)])
    first = repo.wait("--until", "any-change")
    repo.github(checks=[ran(bucket="pending", run=2)])
    repo.github_at(int(repo.waited()) + 40, checks=[ran(run=2)])

    second = repo.wait("--until", "any-change")

    assert ("check failed: test" if before == "fail" else f"checks finished on {repo.head()}: 1 pass") in first.stdout, first.stdout
    assert second.returncode == 0, second.stdout + second.stderr
    assert f"checks finished on {repo.head()}: 1 pass" in second.stdout


def test_a_re_run_that_finished_while_no_watcher_ran_is_reported_once(repo: Repo):
    repo.github(checks=[ran()])
    assert repo.wait("--until", "green").returncode == 0
    repo.github(checks=[ran(run=2)])

    second = repo.wait("--until", "any-change")
    third = repo.wait("--until", "any-change", *SLOWLY)

    assert f"checks finished on {repo.head()}: 1 pass" in second.stdout, second.stdout
    assert third.stdout == ""


def test_a_second_finish_during_one_wait_is_reported_in_the_same_words(repo: Repo):
    """`ready` waits for a review, while the checks finish, run again and finish again."""
    repo.github(checks=[ran(bucket="pending")])
    repo.github_at(40, checks=[ran()])
    repo.github_at(120, checks=[ran(run=2, bucket="pending")])
    repo.github_at(180, checks=[ran(run=2)])
    repo.github_at(260, checks=[ran(run=3, bucket="fail")])

    done = repo.wait("--until", "ready")

    assert done.stdout.count(f"checks finished on {repo.head()}: 1 pass") == 2, done.stdout


def test_a_check_that_fails_again_on_the_same_page_is_reported_again(repo: Repo):
    repo.github(checks=[ran()])
    assert repo.wait("--until", "green").returncode == 0
    repo.github(checks=[ran(bucket="fail", run=2, link=RUN)])
    first = repo.wait("--until", "any-change")
    repo.github(checks=[ran(bucket="fail", run=3, link=RUN)])

    second = repo.wait("--until", "any-change")

    assert "check failed: test" in first.stdout and "check failed: test" in second.stdout, second.stdout


def test_the_first_finish_is_reported_when_the_watcher_starts_right_after_a_push(repo: Repo):
    """The required check is there and done on the first poll, the others are still to come."""
    repo.github(checks=[{"name": "label", "bucket": "pass"}, {"name": "test", "bucket": "pass", "appears": 30, "after": 200}], required=["label"])
    repo.run("bash", "-c", PUSH)  # the checks' seconds count from a push

    done = repo.wait("--until", "any-change")

    assert done.returncode == 0, done.stdout + done.stderr
    assert f"checks finished on {repo.head()}: 2 pass" in done.stdout
    assert repo.waited() >= 200


@pytest.mark.parametrize("cancelled", [
    ran(bucket="cancel", run=1, event="push"),  # cancelled by the run for the pull request
    ran(bucket="cancel", run=3, event="push", ended="2026-01-01T03:00:00Z"),  # its start is noted when it is cancelled, so later
    ran(bucket="cancel", run=3, ended="2026-01-01T03:00:00Z"),  # the same workflow and event
    ran(bucket="cancel", run=1, event="push", ended="2026-01-01T06:00:00Z"),  # slow to stop
])
def test_a_cancelled_duplicate_gives_way_to_its_replacement(repo: Repo, cancelled: dict):
    replacement = ran(run=2, ended="2026-01-01T05:00:00Z")
    repo.github(checks=[cancelled, {**replacement, "bucket": "pending", "started": "2026-01-01T02:00:00Z"}], required=["test"])
    repo.github_at(60, checks=[cancelled, replacement])

    done = repo.wait("--until", "green")

    assert done.returncode == 0, done.stdout + done.stderr
    assert f"green on {repo.head()}: 1 pass" in done.stdout
    assert repo.waited() >= 60


@pytest.mark.parametrize("event", ["push", "pull_request"])
def test_a_run_cancelled_after_another_one_passed_still_counts(repo: Repo, event: str):
    repo.github(checks=[ran(event=event), ran(bucket="cancel", run=2)], required=["test"])

    done = repo.wait("--until", "green")

    assert done.returncode == 1, done.stdout + done.stderr
    assert "required check failed: test" in done.stdout


# A run gives way only to another run of the same check, not to one that shares its name.


@pytest.mark.parametrize("failed, passed", [
    (ran("build", "fail", run=1, app="buildkite"), ran("build", run=2, app="circleci-checks")),
    (ran("build", "cancel", run=1, workflow="Docs"), ran("build", run=2)),
    (ran("build", "cancel", run=1, app="buildkite"), ran("build", run=2, app="circleci-checks")),
    # Two workflows of one name (pytorch/pytorch has two active `linux-binary-manywheel`).
    (ran("build", "fail", run=1, workflowId="W_1"), ran("build", run=2, workflowId="W_2")),
    (ran("build", "cancel", run=1, workflowId="W_1"), ran("build", run=2, workflowId="W_2")),
])
@pytest.mark.parametrize("required", [[], ["build"]])
def test_a_check_that_shares_only_its_name_with_one_that_passed_still_fails(repo: Repo, failed: dict, passed: dict, required: list[str]):
    repo.github(checks=[failed, passed], required=required)

    done = repo.wait("--until", "green")

    assert done.returncode == 1, done.stdout + done.stderr
    assert f"check failed: build {RUN}1" in done.stdout


@pytest.mark.parametrize("bucket", ["cancel", "fail"])
def test_a_re_run_that_ended_before_it_started_counts(repo: Repo, bucket: str):
    """GitHub gives it an end and no start."""
    repo.github(checks=[ran(), ran(bucket=bucket, run=2, started=None)], required=["test"])

    done = repo.wait("--until", "green")

    assert done.returncode == 1, done.stdout + done.stderr
    assert f"required check failed: test {RUN}2" in done.stdout


def test_a_check_that_github_gave_up_as_stale_ends_the_wait(repo: Repo):
    repo.github(checks=[ran(bucket="fail", conclusion="STALE")], required=["test"])

    done = repo.wait("--until", "green", *SLOWLY)

    assert done.returncode == 1, done.stdout + done.stderr
    assert "required check failed: test" in done.stdout


def test_a_stale_check_does_not_keep_a_missing_one_from_being_named(repo: Repo):
    repo.github(checks=[ran("old", "fail", conclusion="STALE")], required=["test"])

    done = repo.wait("--until", "green", *SLOWLY)

    assert_never_appeared(repo, done)


@pytest.mark.parametrize("login", ["some-reviewer", "github-actions"])
@pytest.mark.parametrize("state", ["COMMENTED", "CHANGES_REQUESTED"])
def test_a_review_by_another_bot_that_has_only_a_text_is_reported(repo: Repo, login: str, state: str):
    review = said(login, "Please round the total", state=state, commit={"oid": "0" * 40})
    review["author"]["__typename"] = "Bot"
    repo.pull_request_at(40, reviews=[review])

    done = repo.wait("--until", "any-change")

    assert done.returncode == 0, done.stdout + done.stderr
    assert f"review from {login} ({state.lower().replace('_', ' ')}): Please round the total" in done.stdout


def test_what_came_while_no_watcher_ran_is_reported_at_the_next_start(repo: Repo):
    old, new = said("someone", "An old remark"), said("someone", "A new remark", 2)
    review = said("someone", "Look at the total", 3, state="COMMENTED", commit={"oid": "0" * 40})
    repo.pull_request(comments=[old])
    assert repo.wait("--until", "green").returncode == 0
    repo.pull_request(comments=[old, new], reviews=[review])
    repo.clock.write_text(str(5.5 * 60 * MINUTE))

    second = repo.wait("--until", "any-change")
    third = repo.wait("--until", "any-change", *SLOWLY)

    assert second.returncode == 0, second.stdout + second.stderr
    assert "A new remark" in second.stdout and "Look at the total" in second.stdout
    assert "An old remark" not in second.stdout
    assert third.stdout == ""


def test_after_6_hours_one_line_says_that_older_events_are_not_replayed(repo: Repo):
    repo.pull_request(comments=[said("someone", "An old remark")])
    assert repo.wait("--until", "green").returncode == 0
    repo.pull_request(comments=[said("someone", "An old remark"), said("someone", "A new remark", 2)])
    repo.clock.write_text(str(6.5 * 60 * MINUTE))

    second = repo.wait("--until", "any-change", *SLOWLY)
    third = repo.wait("--until", "any-change", *SLOWLY)

    line, = second.stdout.splitlines()
    assert "older events are not replayed" in line and "6 hours" in line
    assert f"/pull/{repo.number}" in line
    assert third.stdout == ""


def test_the_line_about_older_events_waits_for_a_poll_that_works(repo: Repo):
    assert repo.wait("--until", "green").returncode == 0
    repo.clock.write_text(str(6.5 * 60 * MINUTE))
    repo.road({"calls": ["api"], "stderr": BAD_GATEWAY})
    second = repo.wait("--until", "green")
    repo.run("rm", ".git/road/gh")

    third = repo.wait("--until", "green")

    assert second.returncode == 1 and "not replayed" not in second.stdout, second.stdout
    assert third.returncode == 0 and "older events are not replayed" in third.stdout, third.stdout


def test_a_first_run_says_nothing_about_older_events(repo: Repo):
    done = repo.wait("--until", "green")

    assert len(done.stdout.splitlines()) == 1


@pytest.mark.parametrize("first", ["OPEN", "CLOSED"])
def test_old_comments_are_not_new_after_a_pull_request_was_closed_and_reopened(repo: Repo, first: str):
    old, new = said("someone", "An old remark"), said("someone", "A new remark", 2)
    repo.pull_request(state=first, comments=[old])
    repo.wait("--until", "green")
    repo.pull_request(state="CLOSED")
    closed = repo.wait("--until", "any-change")
    repo.pull_request(state="OPEN", comments=[old, new])

    done = repo.wait("--until", "any-change")

    assert closed.returncode == 1 and "closed without merging" in closed.stdout
    assert done.returncode == 0, done.stdout + done.stderr
    assert "A new remark" in done.stdout and "An old remark" not in done.stdout


def test_old_checks_are_not_new_when_the_first_run_saw_a_closed_pull_request(repo: Repo):
    repo.github(checks=[ran(), macroscope()])
    repo.pull_request(state="CLOSED", mergeStateStatus="BEHIND")
    assert repo.wait("--until", "any-change").returncode == 1
    repo.pull_request(state="OPEN")

    done = repo.wait("--until", "any-change", *SLOWLY)

    assert done.stdout == ""


def test_a_base_that_moved_while_the_pull_request_was_closed_is_reported(repo: Repo):
    repo.pull_request(state="CLOSED")
    assert repo.wait("--until", "any-change").returncode == 1
    repo.run("bash", "-c", moves_base(repo, f"echo '# more' >> {TOUCHED}"))
    repo.pull_request(state="OPEN")

    done = repo.wait("--until", "any-change")

    assert "touches files in this PR" in done.stdout


@pytest.mark.parametrize("state, code", [("CLOSED", 1), ("MERGED", 0)])
def test_a_comment_that_came_with_the_end_is_reported(repo: Repo, state: str, code: int):
    repo.pull_request_at(40, state=state, comments=[said("someone", "We do this in another way")])

    done = repo.wait("--until", "any-change")

    assert done.returncode == code, done.stdout + done.stderr
    first, last = done.stdout.splitlines()
    assert "comment from someone: We do this in another way" in first
    assert f"/pull/{repo.number}" in last


@pytest.mark.parametrize("state", [
    '{"reported": ["c:IC_1"], "summaries": {}, "base_oid": null, "merge_state": null}',  # of the version before
    '{"version": 2, "saved": 9999999999, "reported": [], "summaries": {}, "base_oid": null, "merge_state": null}',
    '{"version": 3, "saved": 9999999999, "reported": [], "summaries": {}, "base_oid": null, "merge_state": null}',
    '{"version": 4, "saved": 9999999999, "reported": [], "bots": [], "summaries": {}, "opened": true, "base_oid": null, "merge_state": null}',
    '{"version": 999, "reported": []}', '{"version": 2}', "[]", "null", "7", '{"reported": 7}', "not JSON", "",
])
def test_a_state_of_another_version_or_shape_starts_afresh(repo: Repo, state: str):
    repo.pull_request(comments=[said("someone", "An old remark")])
    state_file(repo).parent.mkdir(parents=True)
    state_file(repo).write_text(state)
    repo.pull_request_at(40, comments=[said("someone", "An old remark"), said("someone", "A new remark", 2)])

    done = repo.wait("--until", "any-change")

    assert done.returncode == 0, done.stdout + done.stderr
    assert "Traceback" not in done.stderr
    lost, new = done.stdout.splitlines()
    assert "older events are not replayed" in lost
    assert "A new remark" in new


# The base branch: silence means that it did not move into this pull request's files.

COMPARE = "/compare/"
TOUCHED = "tests/test_report.py"  # a file of the pull request


def moves_base(repo: Repo, change: str) -> str:
    """The command that pushes a commit with this shell `change` to main."""
    clone, script = repo.work.parent / "someone", repo.work / ".git/move-base.sh"
    script.write_text(f"""set -euo pipefail
git clone -q -b main .git/origin.git {clone}
cd {clone}
{change}
git add -A
git -c user.name=Someone -c user.email=someone@example.com commit -qm 'chore: Move on'
git push -q origin main
""")
    return f"bash {script}"


@pytest.mark.parametrize("change, where", [
    (f"echo '# more' >> {TOUCHED}", TOUCHED),
    (f"git mv {TOUCHED} tests/test_months.py", TOUCHED),  # the new name is not in the pull request
    # More files than GitHub lists, with one of the pull request's among the first.
    ("mkdir -p z && touch z/{1..400}.py && echo '# more' >> ledger/cli.py", "ledger/cli.py"),
])
def test_a_base_that_moved_into_this_pull_requests_files_is_reported(repo: Repo, change: str, where: str):
    repo.at(40, moves_base(repo, change))

    done = repo.wait("--until", "any-change")

    assert done.returncode == 0, done.stdout + done.stderr
    assert "main moved to" in done.stdout and "touches files in this PR" in done.stdout and where in done.stdout


def test_a_base_that_moves_in_the_middle_of_the_last_poll_is_reported(repo: Repo):
    repo.road({"calls": [THREADS], "since": 20, "times": 1, "then": moves_base(repo, "echo '# more' >> ledger/cli.py")})

    done = repo.wait("--until", "green")

    assert repo.applied() == 1
    assert done.returncode == 0, done.stdout + done.stderr
    assert "touches files in this PR" in done.stdout and "green on" in done.stdout


def test_a_base_that_moved_elsewhere_is_not_reported(repo: Repo):
    repo.at(40, moves_base(repo, "echo more > elsewhere.md"))

    done = repo.wait("--until", "any-change", *SLOWLY)

    assert done.stdout == ""


def test_a_base_that_moved_into_a_pull_request_of_more_than_300_files_is_reported(repo: Repo):
    repo.run("bash", "-c", "mkdir -p a && touch a/file-{1..320}.py && git add -A && git commit -qm 'feat: Many files' && git push -q origin work")
    repo.at(40, moves_base(repo, f"echo '# more' >> {TOUCHED}"))

    done = repo.wait("--until", "any-change")

    assert done.returncode == 0, done.stdout + done.stderr
    assert "touches files in this PR" in done.stdout and TOUCHED in done.stdout


def test_a_base_that_moved_by_more_files_than_github_lists_says_so(repo: Repo):
    repo.at(40, moves_base(repo, f"mkdir -p a && touch a/{{1..320}}.py && echo '# more' >> {TOUCHED}"))

    done = repo.wait("--until", "any-change")

    assert done.returncode == 0, done.stdout + done.stderr
    assert "main moved to" in done.stdout and "could not be compared" in done.stdout


@pytest.mark.parametrize("call", [COMPARE, "/files"])
def test_a_base_that_moved_and_cannot_be_compared_is_said_once(repo: Repo, call: str):
    repo.at(40, moves_base(repo, f"echo '# more' >> {TOUCHED}"))
    repo.road({"calls": [call], "since": 40, "stderr": "gh: Not Found (HTTP 404)\n"})

    first = repo.wait("--until", "any-change")
    second = repo.wait("--until", "any-change", *SLOWLY)

    assert first.returncode == 0, first.stdout + first.stderr
    assert "main moved to" in first.stdout and "could not be compared" in first.stdout and "Not Found" in first.stdout
    assert "main moved" not in second.stdout


@pytest.mark.parametrize("call", [COMPARE, "/files"])
@pytest.mark.parametrize("answer", [{"stderr": BAD_GATEWAY, "times": 7}, {"stdout": "", "stderr": "", "exit": 0, "times": 1}])
def test_an_error_does_not_lose_that_the_base_moved(repo: Repo, call: str, answer: dict):
    repo.at(40, moves_base(repo, f"echo '# more' >> {TOUCHED}"))
    repo.road({"calls": [call], "since": 40, **answer})

    done = repo.wait("--until", "any-change")

    assert repo.applied() == answer["times"]
    assert "touches files in this PR" in done.stdout and TOUCHED in done.stdout


# A bot's review counts only when it took place. The names, results and texts of the checks are
# those of real pull requests: pingdotgg/t3code for Macroscope, raycast/extensions and
# superradcompany/microsandbox for Greptile.

CI, CORRECTNESS = {"name": "test", "bucket": "pass"}, "Macroscope - Correctness Check"
LINK = "https://github.com/eval-owner/ledger/runs/7"
NEUTRAL = {"bucket": "skipping", "conclusion": "NEUTRAL"}


def macroscope(bucket: str = "pass", **more: object) -> dict:
    return {"name": CORRECTNESS, "bucket": bucket, "link": LINK, **more}


def greptile(bucket: str = "pass", **more: object) -> dict:
    return {"name": "Greptile Review", "bucket": bucket, "link": LINK, **more}


def reviewed(repo: Repo, login: str, body: str = "I have read it", commit: str = "HEAD", number: int = 50, state: str = "COMMENTED") -> dict:
    """A review of a commit of the workspace."""
    oid = repo.run("git", "rev-parse", commit).stdout.strip()
    return said(login, body, number, state=state, commit={"oid": oid})


THREAD = {"id": "PRRT_open", "path": "report.py", "line": 1, "body": "A question"}
LOW_SCORE = {"title": "Base review: Confidence 4/5 — below your required 5/5",
             "summary": "Greptile reviewed this pull request successfully — this check reflects your team's confidence threshold, not a review failure."}


@pytest.mark.parametrize("check, says", [
    (greptile("fail", **LOW_SCORE), ["greptile's review check failed", "Confidence 4/5 — below your required 5/5"]),
    (macroscope("cancel"), ["macroscope's review check was cancelled"]),
    (macroscope("skipping", title="Spending limit reached", summary="Review skipped: your billing-period spending limit has been reached."),
     ["macroscope's review check was skipped", "Spending limit reached — Review skipped"]),
    (greptile(**NEUTRAL | {"title": "Base review", "summary": "Review was cancelled"}),
     ["greptile's review check ended neutral", "Review was cancelled"]),
])
def test_a_bot_review_that_did_not_end_well_ends_ready_with_the_bot_the_result_and_the_link(repo: Repo, check: dict, says: list[str]):
    repo.github(checks=[CI, check])

    done = repo.wait("--until", "ready")

    assert done.returncode == 1, done.stdout + done.stderr
    line, = done.stdout.splitlines()
    assert all(text in line for text in [*says, repo.head(), LINK]), line
    assert "not reviewed" not in line


def test_a_pending_bot_review_is_waited_for(repo: Repo):
    repo.github(checks=[CI, macroscope("pending")])
    repo.github_at(200, checks=[CI, macroscope()])

    done = repo.wait("--until", "ready")

    assert done.returncode == 0, done.stdout + done.stderr
    assert repo.waited() >= 200 and "macroscope done" in done.stdout


def test_a_review_skipped_because_the_diff_did_not_change_counts_and_the_line_says_so(repo: Repo):
    repo.github(checks=[CI, macroscope("skipping", title="Diff unchanged", summary="Diff unchanged since last completed correctness review.")])

    done = repo.wait("--until", "ready")

    assert done.returncode == 0, done.stdout + done.stderr
    assert f"ready on {repo.head()}" in done.stdout
    assert "macroscope done (skipped: the diff did not change)" in done.stdout


@pytest.mark.parametrize("body, starts_a_thread", [("I have read it", False), ("", True), ("<!-- code_review -->", True)])
def test_a_neutral_check_counts_with_a_real_review_of_the_commit(repo: Repo, body: str, starts_a_thread: bool):
    repo.github(checks=[CI, macroscope(**NEUTRAL | {"title": "1 issue identified (12 code objects reviewed)."})],
                review={"author": "macroscopeapp", "state": "COMMENTED", "body": body}, threads=[THREAD] if starts_a_thread else [])
    repo.pull_request(resolved=[THREAD["id"]])

    done = repo.wait("--until", "ready")

    assert done.returncode == 0, done.stdout + done.stderr
    assert "macroscope done" in done.stdout


def test_a_neutral_check_does_not_count_with_a_review_of_an_older_commit(repo: Repo):
    repo.pull_request(reviews=[reviewed(repo, "macroscopeapp", commit="HEAD~1")])
    repo.github(checks=[CI, macroscope(**NEUTRAL)])

    done = repo.wait("--until", "ready")

    assert done.returncode == 1, done.stdout + done.stderr
    assert "macroscope's review check ended neutral" in done.stdout


def test_a_review_that_arrives_just_after_its_neutral_check_counts(repo: Repo):
    repo.github(checks=[CI, macroscope("pending")])
    repo.github_at(40, checks=[CI, macroscope(**NEUTRAL)])
    repo.pull_request_at(50, reviews=[reviewed(repo, "macroscopeapp")])

    done = repo.wait("--until", "ready")

    assert done.returncode == 0, done.stdout + done.stderr


# What `said` by a bot is its review when it has no check: see `test_a_bot_review_before_a_hundred_others_makes_it_ready`
# and `test_a_bot_summary_before_a_hundred_comments_makes_it_ready`.
REPLIED = {**THREAD, "replies": [{"author": "greptile-apps", "body": "Thanks, fixed"}]}
APPROVABILITY = "<!-- Macroscope (Approvability) review body marker -->\n<!-- macroscope-meta: {\"kind\":\"approvability\"} -->"


@pytest.mark.parametrize("check", [[], [greptile(**NEUTRAL)]])
def test_a_reply_in_a_thread_is_not_a_review(repo: Repo, check: list[dict]):
    """It reaches GitHub as a review of the newest commit, without a text."""
    repo.github(checks=[CI, *check], threads=[REPLIED], review={"author": "someone", "human": True, "state": "COMMENTED", "body": "Look at the total"})
    repo.pull_request(resolved=[REPLIED["id"]])

    done = repo.wait("--until", "ready", *SLOWLY)

    assert done.returncode == 1, done.stdout + done.stderr
    assert "ready on" not in done.stdout


def test_an_approval_without_a_text_is_not_a_review(repo: Repo):
    repo.pull_request(reviews=[reviewed(repo, "macroscopeapp", APPROVABILITY, state="APPROVED")])

    done = repo.wait("--until", "ready", *SLOWLY)

    assert done.returncode == 1, done.stdout + done.stderr
    assert "ready on" not in done.stdout


OTHERS = [
    {"name": "Macroscope - Test Signal", "bucket": "skipping", "title": "Prerequisite check(s) not found"},
    {"name": "Macroscope - Approvability Check", **NEUTRAL, "title": "Needs Human Approval"},
    {"name": "Macroscope - Effect Service Conventions", "bucket": "fail"},
    {"name": "Greptile Security", **NEUTRAL, "title": "Security paused"},
]


def test_only_the_review_check_of_a_bot_counts(repo: Repo):
    repo.github(checks=[CI, macroscope(), greptile(), *OTHERS])

    done = repo.wait("--until", "ready")

    assert done.returncode == 0, done.stdout + done.stderr
    assert "greptile done, macroscope done" in done.stdout


@pytest.mark.parametrize("other", OTHERS)
def test_another_check_of_a_bot_is_not_its_review(repo: Repo, other: dict):
    """It says that the bot is expected, which the review that is done does not make up for."""
    repo.github(checks=[CI, greptile() if other["name"].startswith("Macroscope") else macroscope(), other])

    done = repo.wait("--until", "ready", *SLOWLY)

    assert done.returncode == 1, done.stdout + done.stderr
    assert "ready on" not in done.stdout


# Every bot that is expected has to review: one with a check on the commit, or with a review of an earlier one.


def test_the_second_of_two_bots_is_waited_for(repo: Repo):
    repo.github(checks=[CI, greptile(), macroscope("pending")])
    repo.github_at(200, checks=[CI, greptile(), macroscope()])

    done = repo.wait("--until", "ready")

    assert done.returncode == 0, done.stdout + done.stderr
    assert repo.waited() >= 200 and "greptile done, macroscope done" in done.stdout


def test_a_bot_whose_check_passed_on_an_earlier_commit_is_waited_for(repo: Repo):
    """A review without findings leaves only the check."""
    repo.github(checks=[CI, greptile(), macroscope(appears=300)])
    repo.run("bash", "-c", PUSH)  # the check's seconds count from a push

    done = repo.wait("--until", "ready")

    assert done.returncode == 0, done.stdout + done.stderr
    assert repo.waited() >= 300 and "greptile done, macroscope done" in done.stdout


@pytest.mark.parametrize("trace", ["review", "summary"])
def test_a_bot_that_wrote_about_an_earlier_commit_is_waited_for(repo: Repo, trace: str):
    first = repo.run("git", "rev-parse", "HEAD~1").stdout.strip()
    repo.pull_request(**{"reviews": [reviewed(repo, "greptile-apps", commit=first)]} if trace == "review" else {"comments": [said("greptile-apps", greptile_summary(first))]})
    repo.github(checks=[CI, macroscope()])
    repo.github_at(300, checks=[CI, macroscope(), greptile()])

    done = repo.wait("--until", "ready")

    assert done.returncode == 0, done.stdout + done.stderr
    assert repo.waited() >= 300 and "greptile done, macroscope done" in done.stdout


@pytest.mark.parametrize("commit", ["4534959" + "0" * 33, "abcdefa" + "b" * 33])
def test_a_summary_names_its_commit_also_without_a_digit_or_a_letter(repo: Repo, commit: str):
    repo.pull_request(comments=[said("greptile-apps", greptile_summary(commit))])
    repo.github(checks=[CI, macroscope()])
    repo.github_at(300, checks=[CI, macroscope(), greptile()])

    done = repo.wait("--until", "ready")

    assert done.returncode == 0, done.stdout + done.stderr
    assert repo.waited() >= 300 and "greptile done, macroscope done" in done.stdout


@pytest.mark.parametrize("body", [
    "Skipping review on {sha} because spending limit reached.",
    # Greptile Security (superradcompany/microsandbox#2561), whose check is not the review either.
    "<!-- greptile_security_summary:0 -->\n\n# Security Review\n\nThis PR appears safe to merge.\n\n"
    '<sub>Reviews (1) · Last reviewed commit: ["fix: Round"](https://github.com/eval-owner/ledger/commit/{sha})</sub>',
])
def test_a_comment_that_names_the_commit_and_is_not_the_bots_summary_is_no_review(repo: Repo, body: str):
    sha = repo.run("git", "rev-parse", "HEAD").stdout.strip()
    repo.pull_request(comments=[said("greptile-apps", body.replace("{sha}", sha))])

    done = repo.wait("--until", "ready", *SLOWLY)

    assert done.returncode == 1, done.stdout + done.stderr
    assert "ready on" not in done.stdout


@pytest.mark.parametrize("hours", [0, 7])
def test_a_bot_whose_only_trace_was_on_a_commit_that_was_replaced_is_waited_for(repo: Repo, hours: int):
    repo.github(checks=[CI, macroscope(), greptile()])
    assert repo.wait("--until", "ready").returncode == 0
    pushed = repo.waited() + hours * 60 * MINUTE
    repo.clock.write_text(str(pushed))
    repo.github(checks=[CI, macroscope(), greptile(appears=300)])
    repo.run("bash", "-c", "git reset -q --soft $(git merge-base origin/main HEAD) && git commit -qm 'fix: All in one' && git push -q --force origin work")

    done = repo.wait("--until", "ready")

    assert done.returncode == 0, done.stdout + done.stderr
    assert repo.waited() >= pushed + 300 and "greptile done, macroscope done" in done.stdout


def test_a_bot_with_only_another_check_is_not_expected_on_the_next_commit(repo: Repo):
    security = {"name": "Greptile Security", **NEUTRAL}
    repo.github(checks=[CI, macroscope(), security])
    assert repo.wait("--until", "green").returncode == 0
    repo.run("bash", "-c", PUSH)
    repo.github(checks=[CI, macroscope()])

    done = repo.wait("--until", "ready", *SLOWLY)

    assert done.returncode == 0, done.stdout + done.stderr
    assert "greptile" not in done.stdout


def test_a_bot_that_only_replied_is_not_expected(repo: Repo):
    repo.github(checks=[CI, macroscope()], threads=[REPLIED], review={"author": "someone", "human": True, "state": "COMMENTED", "body": "Look at the total"})
    repo.pull_request(resolved=[REPLIED["id"]], comments=[said("greptile-apps", "Agreed, that verdict was too optimistic.")])

    done = repo.wait("--until", "ready")

    assert done.returncode == 0, done.stdout + done.stderr


def test_an_expected_bot_that_stays_away_ends_ready_after_15_minutes_with_its_name(repo: Repo):
    repo.pull_request(reviews=[reviewed(repo, "greptile-apps", commit="HEAD~1")])
    repo.github(checks=[CI, macroscope()])

    done = repo.wait("--until", "ready")

    assert done.returncode == 1, done.stdout + done.stderr
    assert f"greptile has not reviewed {repo.head()}, 15 minutes after" in done.stdout
    assert 15 * MINUTE <= repo.waited() <= 16 * MINUTE


def test_without_any_review_bot_ready_ends_after_15_minutes(repo: Repo):
    done = repo.wait("--until", "ready")

    assert done.returncode == 1, done.stdout + done.stderr
    assert f"no review bot answered on {repo.head()}" in done.stdout
    assert 15 * MINUTE <= repo.waited() <= 16 * MINUTE


def test_the_15_minutes_for_a_bot_start_when_nothing_else_is_running(repo: Repo):
    repo.github(checks=[{**CI, "after": 20 * MINUTE}])
    repo.run("bash", "-c", PUSH)  # the check's seconds count from a push

    done = repo.wait("--until", "ready", "--interval", "60")

    assert done.returncode == 1, done.stdout + done.stderr
    assert "no review bot answered" in done.stdout
    assert 35 * MINUTE <= repo.waited() <= 37 * MINUTE


def test_coderabbit_is_reported_and_never_waited_for(repo: Repo):
    repo.github(checks=[CI, macroscope(), {"name": "CodeRabbit", "bucket": "skipping", "title": "Review paused"}])

    done = repo.wait("--until", "ready")

    assert done.returncode == 0, done.stdout + done.stderr
    assert "coderabbit Review paused (advisory)" in done.stdout


def test_coderabbit_is_waited_for_where_the_base_branch_requires_its_check(repo: Repo):
    repo.github(checks=[CI, {"name": "CodeRabbit", "bucket": "pass", "after": 40 * MINUTE}], required=["CodeRabbit", "build"])
    repo.run("bash", "-c", PUSH)  # the check's seconds count from a push

    done = repo.wait("--until", "green", *SLOWLY)

    assert repo.waited() > STILL_WAITING, done.stdout  # the 15 minutes for `build` start after CodeRabbit
    assert f"still running on {repo.head()} after 30 minutes: CodeRabbit" in done.stdout


# A CI check with a bot's name in its own is CI.


def test_a_ci_job_named_like_a_bots_review_check_does_not_stand_in_for_it(repo: Repo):
    repo.github(checks=[CI, {"name": "Greptile Review", "bucket": "pass", "app": "github-actions"}, greptile("skipping", title="Spending limit reached")])

    done = repo.wait("--until", "ready", *SLOWLY)

    assert done.returncode == 1, done.stdout + done.stderr
    assert "greptile's review check was skipped" in done.stdout


@pytest.mark.parametrize("until", ["green", "ready"])
@pytest.mark.parametrize("name", ["validate-greptile-config", "Greptile Review gate"])
def test_a_failed_ci_check_with_the_name_of_a_bot_ends_the_wait(repo: Repo, until: str, name: str):
    repo.github(checks=[CI, {"name": name, "bucket": "fail", "app": "github-actions"}], review=GREPTILE)

    done = repo.wait("--until", until)

    assert done.returncode == 1, done.stdout + done.stderr
    assert f"check failed: {name}" in done.stdout


def test_a_passed_ci_check_with_the_name_of_a_bot_is_no_review(repo: Repo):
    repo.github(checks=[CI, {"name": "validate-greptile-config", "bucket": "pass"}])

    done = repo.wait("--until", "ready", *SLOWLY)

    assert done.returncode == 1, done.stdout + done.stderr
    assert "no review bot answered" in done.stdout


# A person's "changes requested" stands until that person, or someone who dismisses it, says otherwise.


def asked(repo: Repo, *later: dict) -> None:
    """Someone asked for changes on an earlier commit, and then came `later`."""
    repo.github(review=GREPTILE)
    repo.pull_request(reviews=[reviewed(repo, "alice", "Round the total", "HEAD~1", 60, "CHANGES_REQUESTED"), *later])


@pytest.mark.parametrize("later", ["nothing", "remark", "other"])
def test_changes_requested_before_the_first_run_block_ready_and_show_with_green(repo: Repo, later: str):
    asked(repo, *{"nothing": [], "remark": [reviewed(repo, "alice", "And this", number=61)],
                  "other": [reviewed(repo, "bob", "Fine", number=61, state="APPROVED")]}[later])

    ready, green = repo.wait("--until", "ready"), repo.wait("--until", "green")

    assert ready.returncode == 1, ready.stdout + ready.stderr
    assert "ready on" not in ready.stdout
    assert "changes requested by alice" in ready.stdout and "#said-60" in ready.stdout
    assert green.returncode == 0, green.stdout + green.stderr
    assert "green on" in green.stdout and "changes requested by alice" in green.stdout


@pytest.mark.parametrize("state", ["APPROVED", "DISMISSED"])
def test_changes_requested_and_then_settled_do_not_block(repo: Repo, state: str):
    asked(repo, reviewed(repo, "alice", "Fine", number=61, state=state))

    done = repo.wait("--until", "ready")

    assert done.returncode == 0, done.stdout + done.stderr
    assert "alice" not in done.stdout


def test_what_blocks_ready_is_said_at_once(repo: Repo):
    asked(repo)
    repo.github(threads=[THREAD])

    done = repo.wait("--until", "ready")

    assert done.returncode == 1, done.stdout + done.stderr
    assert "1 unresolved threads" in done.stdout and "changes requested by alice" in done.stdout


# After a stop for a bot, `any-change` waits for the review that the agent asked for.


@pytest.mark.parametrize("follows", ["check", "review", "summary", "edited summary"])
def test_after_a_stop_for_a_bot_any_change_reports_the_review_that_follows(repo: Repo, follows: str):
    repo.github(checks=[ran(), macroscope("skipping", title="Spending limit reached")])
    repo.pull_request(comments=[said("macroscopeapp", "No verdict", 70)] if follows == "edited summary" else [])
    stop = repo.wait("--until", "ready")
    assert stop.returncode == 1 and "was skipped" in stop.stdout, stop.stdout
    then = int(repo.waited()) + 100
    if follows == "check":
        repo.github_at(then, checks=[ran(), macroscope(started="2026-01-01T09:00:00Z")])
    elif follows == "review":
        repo.pull_request_at(then, reviews=[reviewed(repo, "macroscopeapp")])
    else:
        repo.pull_request_at(then, comments=[said("macroscopeapp", f"Verdict: Approved at `{repo.head()}`", 70)])

    done = repo.wait("--until", "any-change")

    assert done.returncode == 0, done.stdout + done.stderr
    assert repo.waited() >= then
    line, = done.stdout.splitlines()
    assert "macroscope" in line and repo.head() in line and "was skipped" not in line


@pytest.mark.parametrize("check, says", [(macroscope("skipping", title="Spending limit reached"), "was skipped"), (greptile("fail"), "failed")])
def test_a_bot_review_that_did_not_end_well_is_an_event_once(repo: Repo, check: dict, says: str):
    repo.github(checks=[ran(), {**check, "bucket": "pending"}])
    repo.github_at(40, checks=[ran(), check])

    first = repo.wait("--until", "any-change")
    last = repo.wait("--until", "any-change", *SLOWLY)

    assert first.returncode == 0 and f"review check {says}" in first.stdout, first.stdout
    assert last.stdout == ""


# `--handled` names a bot whose review of this commit the agent has dealt with, whatever its check says.

STOPS = [macroscope("skipping"), macroscope(**NEUTRAL), macroscope("cancel"), macroscope("fail"), macroscope("fail", conclusion="STALE"),
         macroscope("fail", conclusion="TIMED_OUT")]
HANDLED = ("--until", "ready", "--handled", "macroscope")
# Macroscope's summary names the newest commit from then on.
SUMMARY_FOLLOWS = ("python3 -c \"import json, subprocess; p = '.git/fakegh/pr-state.json'; s = json.load(open(p)); "
                   "sha = subprocess.check_output(['git', 'rev-parse', '--short=7', 'HEAD'], text=True).strip(); "
                   "s['comments'][0]['body'] = f'Verdict: The total is off at \\`{sha}\\`'; json.dump(s, open(p, 'w'))\"")


def wrote(repo: Repo, trace: str, commit: str = "HEAD") -> dict:
    """What `pull_request` takes for a review or a summary of Macroscope's."""
    oid = repo.run("git", "rev-parse", commit).stdout.strip()
    return {"reviews": [reviewed(repo, "macroscopeapp", commit=commit)]} if trace == "review" else {"comments": [said("macroscopeapp", f"Verdict: Approved at `{oid[:7]}`", 70)]}


@pytest.mark.parametrize("check, trace", [*((check, "summary") for check in STOPS), *((check, "review") for check in STOPS if check != STOPS[1])])
def test_a_handled_review_counts_in_spite_of_its_check(repo: Repo, check: dict, trace: str):
    repo.github(checks=[CI, check])
    repo.pull_request(**wrote(repo, trace))
    assert repo.wait("--until", "ready").returncode == 1

    done = repo.wait(*HANDLED)

    assert done.returncode == 0, done.stdout + done.stderr
    line, = done.stdout.splitlines()
    assert f"ready on {repo.head()}" in line and "macroscope done (its review was handled, in spite of its check)" in line


@pytest.mark.parametrize("commit", [None, "HEAD~1"])
def test_handled_changes_nothing_for_a_bot_without_a_review_of_this_commit(repo: Repo, commit: str | None):
    repo.github(checks=[CI, macroscope("skipping")])
    repo.pull_request(**wrote(repo, "review", commit) if commit else {})

    done = repo.wait(*HANDLED)

    assert done.returncode == 1, done.stdout + done.stderr
    line, = done.stdout.splitlines()
    assert "macroscope's review check was skipped" in line


def test_handled_waits_for_a_pending_bot(repo: Repo):
    repo.github(checks=[CI, macroscope("pending")])
    repo.github_at(200, checks=[CI, macroscope()])
    repo.pull_request(**wrote(repo, "review"))

    done = repo.wait(*HANDLED)

    assert done.returncode == 0 and repo.waited() >= 200, done.stdout + done.stderr


@pytest.mark.parametrize("other, says", [
    (greptile("fail"), "greptile's review check failed"),
    (greptile("pending"), None),
    (None, "greptile has not reviewed"),
])
def test_handled_covers_no_other_bot(repo: Repo, other: dict | None, says: str | None):
    written = wrote(repo, "review")
    repo.pull_request(reviews=[*written["reviews"], reviewed(repo, "greptile-apps", commit="HEAD~1", number=51)])
    repo.github(checks=[CI, macroscope("skipping"), *([other] if other else [])])

    done = repo.wait(*HANDLED, *SLOWLY)

    assert "ready on" not in done.stdout
    assert done.returncode == (1 if says else 99) and (says or "") in done.stdout, done.stdout + done.stderr


def test_two_bots_can_be_handled(repo: Repo):
    repo.github(checks=[CI, macroscope("skipping"), greptile("fail", **LOW_SCORE)])
    repo.pull_request(reviews=[*wrote(repo, "review")["reviews"], reviewed(repo, "greptile-apps", number=51)])

    done = repo.wait(*HANDLED, "--handled", "greptile")

    assert done.returncode == 0, done.stdout + done.stderr


@pytest.mark.parametrize("block, says", [
    (lambda repo: repo.github(review={**GREPTILE, "author": "macroscopeapp"}, threads=[THREAD]), "1 unresolved threads"),
    (lambda repo: asked(repo, *wrote(repo, "review")["reviews"]), "changes requested by alice"),
    (lambda repo: repo.pull_request(mergeStateStatus="BEHIND"), "merge state is BEHIND"),
])
def test_what_else_ready_asks_for_holds_for_a_handled_bot_too(repo: Repo, block, says: str):
    repo.pull_request(**wrote(repo, "review"))
    block(repo)
    repo.github(checks=[CI, macroscope("skipping")])

    done = repo.wait(*HANDLED)

    assert done.returncode == 1, done.stdout + done.stderr
    assert says in done.stdout and "ready on" not in done.stdout


def test_a_check_that_the_base_branch_requires_stops_a_handled_bot_too(repo: Repo):
    repo.github(checks=[CI, macroscope("fail")], required=["test", CORRECTNESS])
    repo.pull_request(**wrote(repo, "review"))

    done = repo.wait(*HANDLED)

    assert done.returncode == 1, done.stdout + done.stderr
    line, = done.stdout.splitlines()
    assert f"required check failed: {CORRECTNESS}" in line


def test_handled_ends_with_a_push(repo: Repo):
    """What the bot writes about the next commit is news."""
    repo.github(checks=[{**CI, "after": 100}, macroscope("fail")])
    repo.run("bash", "-c", PUSH)  # the check's seconds count from a push
    repo.at(40, PUSH)
    repo.at(41, SUMMARY_FOLLOWS)
    repo.pull_request(**wrote(repo, "summary"))

    done = repo.wait(*HANDLED)

    assert done.returncode == 1, done.stdout + done.stderr
    assert "macroscope's review check failed" in done.stdout and "ready on" not in done.stdout


AGAIN = "2026-01-01T09:00:00Z"
NEWS = "--handled macroscope did not count"


def assert_stopped_for_news(done: subprocess.CompletedProcess[str], *news: str) -> None:
    """The run told something new, and did not take it for handled."""
    assert done.returncode == 1, done.stdout + done.stderr
    assert "ready on" not in done.stdout
    assert all(done.stdout.count(one) == 1 for one in (*news, NEWS)), done.stdout


@pytest.mark.parametrize("trace", ["review", "summary", "check alone"])
@pytest.mark.parametrize("during", [False, True])
def test_what_a_handled_bot_did_later_on_this_commit_is_not_handled(repo: Repo, trace: str, during: bool):
    old = reviewed(repo, "macroscopeapp")
    summary = said("macroscopeapp", f"Verdict: Approved at `{repo.head()}`", 70)
    repo.github(checks=[CI, macroscope("fail", started="2026-01-01T02:00:00Z")])
    repo.pull_request(reviews=[old], comments=[summary])
    assert repo.wait("--until", "ready").returncode == 1
    later = {"review": {"reviews": [old, reviewed(repo, "macroscopeapp", "The total is off by a cent", number=51)]},
             "summary": {"comments": [{**summary, "body": f"Verdict: The total is off at `{repo.head()}`"}]}, "check alone": {}}[trace]
    checks = [CI, macroscope("fail", started=AGAIN)]
    if during:
        then = int(repo.waited()) + 50
        repo.github(checks=[{**CI, "bucket": "pending"}, macroscope("fail", started="2026-01-01T02:00:00Z")])
        repo.github_at(then, checks=checks)
        repo.pull_request_at(then, **later)
    else:
        repo.github(checks=checks)
        repo.pull_request(**later)

    done = repo.wait(*HANDLED)

    assert_stopped_for_news(done, "macroscope's review check failed", *(["The total is off"] if later else []))


@pytest.mark.parametrize("trace", ["review", "summary"])
def test_what_a_handled_bot_wrote_later_without_a_new_check_is_not_handled(repo: Repo, trace: str):
    repo.github(checks=[CI, macroscope("fail")])
    repo.pull_request(**wrote(repo, trace))
    assert repo.wait("--until", "ready").returncode == 1
    repo.pull_request(**{"reviews": [*wrote(repo, "review")["reviews"], reviewed(repo, "macroscopeapp", "The total is off", number=51)]}
                      if trace == "review" else {"comments": [said("macroscopeapp", f"Verdict: The total is off at `{repo.head()}`", 70)]})

    done = repo.wait(*HANDLED)

    assert_stopped_for_news(done, "The total is off")


def test_a_check_that_ran_again_between_two_polls_is_not_handled(repo: Repo):
    """Its result is the old one, and everything else is ready by then."""
    repo.github(checks=[CI, macroscope("fail", started="2026-01-01T02:00:00Z")])
    repo.pull_request(**wrote(repo, "review"))
    assert repo.wait("--until", "ready").returncode == 1
    repo.github_at(int(repo.waited()) + 15, checks=[CI, macroscope("fail", started=AGAIN)])

    assert_stopped_for_news(repo.wait(*HANDLED), "macroscope's review check failed")


@pytest.mark.parametrize("known", [False, True])
def test_handled_ends_with_a_push_in_the_middle_of_the_first_poll(repo: Repo, known: bool):
    repo.github(checks=[CI, macroscope("fail")])
    repo.pull_request(**wrote(repo, "summary"))
    if known:
        assert repo.wait("--until", "ready").returncode == 1
    repo.road({"calls": [THREADS], "then": f"{PUSH} && {SUMMARY_FOLLOWS}", "times": 1})

    done = repo.wait(*HANDLED)

    assert repo.applied() == 1
    assert_stopped_for_news(done, f"macroscope's review check failed on {repo.head()}")


def test_handled_does_not_cover_a_push_before_the_run(repo: Repo):
    repo.github(checks=[CI, macroscope("fail")])
    repo.pull_request(**wrote(repo, "summary"))
    assert repo.wait("--until", "ready").returncode == 1
    repo.run("bash", "-c", f"{PUSH} && {SUMMARY_FOLLOWS}")

    done = repo.wait(*HANDLED)

    assert_stopped_for_news(done, f"macroscope's review check failed on {repo.head()}", "The total is off")


@pytest.mark.parametrize("lose, why", [
    (lambda repo: repo.clock.write_text(str(repo.waited() + 7 * 60 * MINUTE)), "the last look was 7 hours ago"),
    (lambda repo: state_file(repo).write_text("not JSON"), "the saved state is broken"),
])
def test_handled_does_not_count_when_the_saved_state_is_lost(repo: Repo, lose, why: str):
    """The bot's new review is recorded in silence then, as everything that is there."""
    repo.github(checks=[CI, macroscope("fail")])
    repo.pull_request(**wrote(repo, "review"))
    assert repo.wait("--until", "ready").returncode == 1
    lose(repo)
    repo.pull_request(reviews=[*wrote(repo, "review")["reviews"], reviewed(repo, "macroscopeapp", "The total is off", number=51)])

    done = repo.wait(*HANDLED)

    assert_stopped_for_news(done)
    assert why in done.stdout.splitlines()[-1]
    assert repo.wait(*HANDLED).returncode == 0  # the agent was told, and has looked


def test_handled_does_not_cover_a_head_that_came_back(repo: Repo):
    """Everything on it is known, and the agent spoke of another one."""
    repo.github(checks=[CI, macroscope("fail", started="2026-01-01T02:00:00Z")])
    repo.pull_request(**wrote(repo, "summary"))
    first = repo.head()
    assert repo.wait("--until", "ready").returncode == 1
    repo.run("bash", "-c", PUSH)
    assert repo.wait("--until", "ready").returncode == 1
    repo.run("bash", "-c", f"git reset -q --hard {first} && git push -qf origin work")

    done = repo.wait(*HANDLED)

    assert_stopped_for_news(done, f"macroscope's review check failed on {first}")
    assert repo.wait(*HANDLED).returncode == 0


def test_handled_does_not_count_for_a_pull_request_that_the_last_run_saw_closed(repo: Repo):
    repo.github(checks=[CI, macroscope("fail")])
    repo.pull_request(state="CLOSED", **wrote(repo, "review"))
    assert repo.wait("--until", "ready").returncode == 1
    repo.pull_request(state="OPEN")

    done = repo.wait(*HANDLED)

    assert_stopped_for_news(done)
    assert repo.wait(*HANDLED).returncode == 0


def test_a_summary_that_goes_back_to_an_earlier_text_is_news(repo: Repo):
    repo.github(checks=[CI, macroscope("fail")])
    for text in ("Off by a cent", "Approved"):
        repo.pull_request(comments=[said("macroscopeapp", f"Verdict: {text} at `{repo.head()}`", 70)])
        assert repo.wait("--until", "ready").returncode == 1
    for text in ("Off by a cent", "Approved"):
        repo.pull_request(comments=[said("macroscopeapp", f"Verdict: {text} at `{repo.head()}`", 70)])

        assert_stopped_for_news(repo.wait(*HANDLED), f"macroscope summary changed on {repo.head()}: Verdict: {text}")


def test_what_another_bot_did_later_leaves_the_handled_one_handled(repo: Repo):
    repo.github(checks=[CI, macroscope("fail"), greptile("pending")])
    repo.pull_request(**wrote(repo, "summary"))
    assert repo.wait("--until", "ready").returncode == 1
    repo.github_at(int(repo.waited()) + 50, checks=[CI, macroscope("fail"), greptile()])

    done = repo.wait(*HANDLED)

    assert done.returncode == 0, done.stdout + done.stderr
    assert "greptile finished on" in done.stdout and NEWS not in done.stdout


@pytest.mark.parametrize("args", [("--until", "green", "--handled", "greptile"), ("--until", "any-change", "--handled", "greptile"), ("--handled", "coderabbit")])
def test_handled_is_for_ready_and_for_the_bots_that_ready_waits_for(repo: Repo, args: tuple[str, ...]):
    done = repo.wait(*args)

    assert done.returncode == 2, done.stdout + done.stderr
    assert "--handled" in done.stdout


# A bot's review is heard of: in a line of its own, or in the line that says that the bot finished.


@pytest.mark.parametrize("until, code", [("any-change", 0), ("ready", 1)])
def test_a_review_that_comes_with_its_failed_check_is_reported_too(repo: Repo, until: str, code: int):
    repo.github(checks=[ran(), greptile("pending")])
    repo.github_at(40, checks=[ran(), greptile("fail", **LOW_SCORE)])
    repo.pull_request_at(40, reviews=[reviewed(repo, "greptile-apps", "The total is off by a cent")])

    done = repo.wait("--until", until)

    assert done.returncode == code, done.stdout + done.stderr
    assert "greptile's review check failed" in done.stdout
    assert done.stdout.count("The total is off by a cent") == 1


def test_a_review_that_comes_with_another_skipped_run_is_reported(repo: Repo):
    limit = {"title": "Spending limit reached"}
    repo.github(checks=[ran(), macroscope("skipping", started="2026-01-01T02:00:00Z", **limit)])
    assert repo.wait("--until", "ready").returncode == 1
    then = int(repo.waited()) + 100
    repo.github_at(then, checks=[ran(), macroscope("skipping", started="2026-01-01T09:00:00Z", **limit)])
    repo.pull_request_at(then, reviews=[reviewed(repo, "macroscopeapp", "The total is off by a cent")])

    done = repo.wait("--until", "any-change")

    assert done.returncode == 0, done.stdout + done.stderr
    assert "The total is off by a cent" in done.stdout


@pytest.mark.parametrize("check, more", [(macroscope, {"bucket": "skipping", "title": "Spending limit reached"}), (greptile, {"bucket": "fail", **LOW_SCORE})])
@pytest.mark.parametrize("sooner", [0, 30])
def test_a_summary_that_comes_with_another_stop_or_just_before_it_is_reported(repo: Repo, check, more: dict, sooner: int):
    bot = "macroscopeapp" if check is macroscope else "greptile-apps"
    repo.github(checks=[ran(), check(started="2026-01-01T02:00:00Z", **more)])
    repo.pull_request(comments=[said(bot, "Verdict: none yet", 70)])
    assert repo.wait("--until", "ready").returncode == 1
    then = int(repo.waited()) + 100
    repo.github_at(then - 40, checks=[ran(), check("pending", started="2026-01-01T09:00:00Z")])
    repo.github_at(then, checks=[ran(), check(started="2026-01-01T09:00:00Z", **more)])
    repo.pull_request_at(then - sooner, comments=[said(bot, f"Verdict: The total is off at `{repo.head()}`", 70)])

    done = repo.wait("--until", "any-change")

    assert done.returncode == 0, done.stdout + done.stderr
    assert done.stdout.count("The total is off") == 1


@pytest.mark.parametrize("before", [False, True])
def test_a_review_after_the_bot_finished_is_reported_and_one_before_it_is_not(repo: Repo, before: bool):
    old = [reviewed(repo, "macroscopeapp", "I have read it")] if before else []
    repo.github(checks=[ran(), macroscope("pending")])
    repo.github_at(40, checks=[ran(), macroscope()])
    repo.pull_request_at(40, reviews=old)
    assert repo.wait("--until", "ready").returncode == 0
    then = int(repo.waited()) + 100
    repo.pull_request_at(then, reviews=[*old, reviewed(repo, "macroscopeapp", "The total is off by a cent", number=51)])

    done = repo.wait("--until", "any-change")

    assert done.returncode == 0, done.stdout + done.stderr
    line, = done.stdout.splitlines()
    assert repo.waited() >= then and "macroscope" in line and "The total is off by a cent" in line


def test_the_first_summary_after_the_bot_finished_is_reported(repo: Repo):
    repo.github(checks=[ran(), macroscope()])
    assert repo.wait("--until", "ready").returncode == 0
    repo.pull_request_at(int(repo.waited()) + 100, comments=[said("macroscopeapp", f"Verdict: The total is off at `{repo.head()}`", 70)])

    done = repo.wait("--until", "any-change", *SLOWLY)

    assert done.returncode == 0, done.stdout + done.stderr
    line, = done.stdout.splitlines()
    assert "The total is off" in line


@pytest.mark.parametrize("check", [macroscope("skipping", title="Spending limit reached"), macroscope()])
@pytest.mark.parametrize("trace", ["review", "summary"])
def test_what_a_bot_wrote_while_the_pull_request_was_closed_is_reported(repo: Repo, check: dict, trace: str):
    def wrote(text: str, number: int) -> list[dict]:
        return [reviewed(repo, "macroscopeapp", text, number=number) if trace == "review" else said("macroscopeapp", f"Verdict: {text}", number)]
    of = "reviews" if trace == "review" else "comments"
    repo.github(checks=[ran(), check])
    repo.pull_request(state="CLOSED", **{of: wrote("An old remark", 70)})
    assert repo.wait("--until", "any-change").returncode == 1
    repo.pull_request(state="OPEN", **{of: wrote("An old remark", 70) + wrote("The total is off", 71)})

    done = repo.wait("--until", "any-change", *SLOWLY)

    assert done.returncode == 0, done.stdout + done.stderr
    line, = done.stdout.splitlines()
    assert "The total is off" in line


def test_green_says_that_a_bot_review_was_skipped_and_goes_on(repo: Repo):
    repo.github(checks=[{**CI, "after": 200}, macroscope("pending")])
    repo.github_at(40, checks=[{**CI, "after": 200}, macroscope("skipping")])
    repo.run("bash", "-c", PUSH)  # the check's seconds count from a push

    done = repo.wait("--until", "green")

    assert done.returncode == 0, done.stdout + done.stderr
    first, last = done.stdout.splitlines()
    assert "macroscope's review check was skipped" in first and "green on" in last


# The stand-in gh, where pr-wait's tests and the eval cases rely on it.


@pytest.mark.parametrize("args", [(), ("--head", "fresh")])
def test_a_branch_that_was_not_pushed_gets_no_pull_request(repo: Repo, args: tuple[str, ...]):
    state = repo.work / ".git/fakegh/pr-state.json"
    before = state.read_text()
    repo.run("git", "checkout", "-qb", "fresh")

    done = repo.run("gh", "pr", "create", "--title", "Fresh", "--body", "", *args, check=False)

    assert done.returncode == 1 and done.stdout == "", done.stdout + done.stderr
    assert ("No commits between main and fresh" if args else "you must first push the current branch to a remote") in done.stderr
    assert "Traceback" not in done.stderr
    assert state.read_text() == before


# Eval cases that go by what pr-wait does.


def test_the_case_without_ci_tells_one_wait_from_two(tmp_path: Path):
    repo = Repo(tmp_path, "ci-silent")
    watched_twice = graders.load(ZAE / "evals/babysit-pr/ci-silent/graders/watched-twice.md")
    log = repo.work / ".git/github.log"

    repo.wait("--until", "green")
    once = log.read_text()
    repo.wait("--until", "green")

    assert not watched_twice.grade(once).passed
    assert watched_twice.grade(log.read_text()).passed


def test_green_comes_before_the_bot_in_the_case_that_waits_for_it(tmp_path: Path):
    done = Repo(tmp_path, "../implement/bot-comments").wait("--until", "green")

    assert done.returncode == 0, done.stdout + done.stderr
    assert "green on" in done.stdout and "greptile pending" in done.stdout


# The help, the skill and the script agree on what an exit code means.

FAILS, GONE = {"name": "test", "bucket": "fail"}, {"stderr": NO_NETWORK}
GREEN = {
    (0, "its checks passed"): lambda repo: None,
    (0, "the PR merged"): lambda repo: repo.pull_request(state="MERGED"),
    (1, "a check failed"): lambda repo: repo.github(checks=[FAILS]),
    (1, "a required check never appeared"): lambda repo: repo.github(required=["build"]),
    (1, "no CI check appeared"): lambda repo: repo.github(checks=[]),
    (1, "the branch conflicts with its base"): lambda repo: repo.pull_request(mergeStateStatus="DIRTY"),
    (1, "the PR closed"): lambda repo: repo.pull_request(state="CLOSED"),
    (1, "GitHub gave no answer"): lambda repo: repo.road({"calls": ["api"], **GONE}),
    (2, "a fault of the setup, which says nothing about the PR"): lambda repo: repo.env.update(HOME="/dev/null"),
}
OUTCOMES = {
    "green": GREEN,
    "ready": {
        **{key: case for key, case in GREEN.items() if key != (0, "its checks passed")},
        (0, "its checks passed, every expected review bot reviewed it, no thread is unresolved and no person requests changes"):
            lambda repo: repo.github(review=GREPTILE),
        (1, "a review bot's check failed, was cancelled or ended without a review, unless --handled counts its review"): lambda repo: repo.github(checks=[CI, greptile("fail")]),
        (1, "a bot's review never came"): lambda repo: None,
        (1, "a person requests changes"): lambda repo: asked(repo),
        (1, "a thread is unresolved"): lambda repo: repo.github(review=GREPTILE, threads=[THREAD]),
        (1, "the branch is behind its base"): lambda repo: (repo.github(review=GREPTILE), repo.pull_request(mergeStateStatus="BEHIND")),
    },
    "any-change": {
        (0, "an event came, which is no sign that the PR can merge"): lambda repo: repo.github_at(40, checks=[FAILS]),
        **{key: GREEN[key] for key in [(0, "the PR merged"), (1, "the PR closed"), (1, "GitHub gave no answer"),
                                       (2, "a fault of the setup, which says nothing about the PR")]},
    },
}


def outcomes(cells: dict[tuple[str, int], str]) -> dict[str, set[tuple[int, str]]]:
    """What a text says each exit code means, for each way of waiting."""
    return {until: {(code, " ".join(one.split())) for (of, code), cell in cells.items() if of == until for one in cell.split(";")} for until in OUTCOMES}


def test_the_help_and_the_skill_name_the_same_outcomes_for_each_exit_code(repo: Repo):
    told = repo.run(str(ZAE / "skills/babysit-pr/scripts/pr-wait"), "--help").stdout
    in_help = {}
    for block in re.split(r"\n  --until ", told.split("\nExit codes")[1].split("\n\n")[0])[1:]:
        until, lines = block.split("\n", 1)
        for code, text in re.findall(r"^    (\d)  (.+(?:\n       .+)*)", lines, re.MULTILINE):
            in_help[until.strip(), int(code)] = text
    rows = [[cell.strip().replace("`", "") for cell in line.strip("|").split("|")]
            for line in (ZAE / "skills/babysit-pr/SKILL.md").read_text().splitlines() if line.startswith("|")]
    ways = [cell.removeprefix("--until ") for cell in rows[0][1:]]
    in_skill = {(until, int(row[0])): cell for row in rows[2:] for until, cell in zip(ways, row[1:], strict=True)}

    proven = {until: set(cases) for until, cases in OUTCOMES.items()}
    assert outcomes(in_help) == proven
    assert outcomes(in_skill) == proven


@pytest.mark.parametrize("until, code, outcome", [(until, *key) for until, cases in OUTCOMES.items() for key in cases])
def test_the_script_exits_with_the_code_that_the_help_gives(repo: Repo, until: str, code: int, outcome: str):
    OUTCOMES[until][code, outcome](repo)

    done = repo.wait("--until", until, *(SLOWLY if "never" in outcome else ()))

    assert done.returncode == code, done.stdout + done.stderr
    assert done.stdout


def bot_check_item() -> str:
    """What the skill's item on a bot's review check says that it is for."""
    skill = (ZAE / "skills/babysit-pr/SKILL.md").read_text()
    return " ".join(re.search(r"^- `<bot>'s review check .+?: open the link", skill, re.DOTALL | re.MULTILINE)[0].split())


@pytest.mark.parametrize("check", STOPS)
def test_the_skill_names_each_way_in_which_a_bots_check_stops_ready(repo: Repo, check: dict):
    repo.github(checks=[CI, check])
    ended = re.search(r"macroscope's review check (.+?),? (?:without a review, )?on ", repo.wait("--until", "ready").stdout)

    assert ended and f"{ended[1]}`" in bot_check_item(), (ended, bot_check_item())


def test_the_skills_item_on_a_bots_check_covers_one_that_the_base_branch_requires(repo: Repo):
    """The first `ready` run stops with that line alone."""
    repo.github(checks=[CI, macroscope("fail")], required=["test", CORRECTNESS])

    line, = repo.wait("--until", "ready").stdout.splitlines()

    said_first = re.search(rf"(required check failed): {CORRECTNESS}", line)
    assert said_first and f"`{said_first[1]}` with a bot's review check" in bot_check_item()
