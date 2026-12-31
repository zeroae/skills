"""pr-wait, run against the stand-in GitHub of babysit-pr's eval cases."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from conftest import REPO

ZAE = REPO / "plugins/zae"


def test_a_conflicting_branch_with_merge_commits_is_not_told_to_rebase(tmp_path: Path):
    work = tmp_path / "work"
    work.mkdir()
    subprocess.run(["bash", str(ZAE / "evals/babysit-pr/base-conflicts/scaffold.sh")], cwd=work, check=True, capture_output=True)
    env = {**os.environ, "HOME": str(tmp_path), "PATH": f"{work}/.git/fakebin:{os.environ['PATH']}"}
    number = subprocess.run(["gh", "pr", "view", "--json", "number", "--jq", ".number"], cwd=work, env=env, check=True, capture_output=True, text=True).stdout.strip()

    done = subprocess.run([str(ZAE / "skills/babysit-pr/scripts/pr-wait"), number], cwd=work, env=env, capture_output=True, text=True, timeout=60)

    assert done.returncode == 1, done.stderr
    assert done.stdout == (
        f"#{number} merge state is DIRTY: the branch conflicts with main, "
        "merge main into it (rebase only a branch without merge commits)\n"
    )
