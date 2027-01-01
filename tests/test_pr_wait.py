"""pr-wait, run against the stand-in GitHub of babysit-pr's eval cases."""
from __future__ import annotations

import json
import os
import subprocess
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
        self.env = {**os.environ, "HOME": str(tmp_path), "PATH": f"{self.work}/.git/fakebin:{os.environ['PATH']}",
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

    def outage(self, times: int) -> Path:
        """The base branch answers 502 to the next calls, and a line in the returned file counts each."""
        gh, tries = self.work / ".git/outage/gh", self.work / ".git/outage/tries"
        gh.parent.mkdir()
        tries.touch()
        gh.write_text(f"""#!/usr/bin/env bash
if [[ "$*" == *"/branches/main "* && "$*" != *"/rules/"* ]] && [ "$(wc -l < {tries})" -lt {times} ]; then
  echo >> {tries}
  echo "gh: Server Error (HTTP 502)" >&2
  exit 1
fi
exec {self.work}/.git/fakebin/gh "$@"
""")
        gh.chmod(0o755)
        self.env["PATH"] = f"{gh.parent}:{self.env['PATH']}"
        return tries

    def head(self) -> str:
        return self.run("git", "rev-parse", "HEAD").stdout[:7]

    def wait(self, *args: str) -> subprocess.CompletedProcess[str]:
        return self.run(str(ZAE / "skills/babysit-pr/scripts/pr-wait"), self.number, *args, check=False)

    def waited(self) -> float:
        return float(self.clock.read_text())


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
    tries = repo.outage(5)  # as often as gh is tried in one poll

    done = repo.wait("--until", "green")

    assert tries.read_text().count("\n") == 5
    assert repo.waited() > STILL_WAITING, done.stdout
    assert done.stdout == ""


def test_a_first_run_that_an_outage_ends_does_not_make_old_comments_new(repo: Repo):
    state = repo.work / ".git/fakegh/pr-state.json"
    pr = json.loads(state.read_text())
    pr["comments"].append({"id": "IC_1", "databaseId": 1, "url": f"{pr['url']}#issuecomment-1", "body": "An old remark",
                           "author": {"login": "someone", "__typename": "User"}, "createdAt": "2026-01-01T00:00:00Z"})
    state.write_text(json.dumps(pr))
    tries = repo.outage(50)
    first = repo.wait("--until", "any-change")
    assert first.returncode == 1 and "GitHub unreachable" in first.stdout, first.stdout
    assert tries.read_text().count("\n") == 50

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
