"""Print a T3 thread, or part of one: thread.py <link or id> [--search WORD | --from N --count M]."""
import runpy
import subprocess
from pathlib import Path

git = subprocess.check_output(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], text=True).strip()
runpy.run_path(str(Path(git, "threads", "client.py")), run_name="__main__")
