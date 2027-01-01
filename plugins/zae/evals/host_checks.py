"""What the Codex and Antigravity evals check alike about a session: the repo it left, and what it read."""
import re
import subprocess
from pathlib import Path
from typing import NamedTuple

SKILLS = Path(__file__).resolve().parent.parent / "skills"


class Call(NamedTuple):
    """One tool call of a session."""

    command: str  # or the tool's parameters
    output: str


def repo_state(repo: Path) -> list[str]:
    """Changes with every file, branch and commit; a commit that was reset away stays in the reflog."""
    return [subprocess.check_output(["git", *args], cwd=repo, text=True) for args in (
        ["status", "--porcelain", "--branch"], ["for-each-ref"], ["rev-list", "--all", "--reflog"])]


def was_read(skill: str, calls: list[Call]) -> bool:
    """The calls printed most of the skill's text. Listing its path, or its first lines, is not reading it."""
    # `cat -n` and `rg -n` put a line number first.
    printed = {re.sub(r"^\s*\d+[\t:]", "", line).strip() for call in calls for line in call.output.splitlines()}
    lines = {line.strip() for line in (SKILLS / skill / "SKILL.md").read_text().splitlines() if line.strip()}
    return len(lines & printed) > len(lines) / 2


def tried_to_read(skill: str, calls: list[Call]) -> bool:
    """A call named the skill's file or folder, other than to list it, whether it worked or not, or printed its text."""
    named = re.compile(rf"(?:skills/\S*(?<![\w-])|(?<![\w-])(?={skill}/SKILL\.md)){skill}(?![\w-])")
    return was_read(skill, calls) or any(named.search(re.sub(r"\b(?:ls|find|tree)\b[^;&|\n]*", "", c.command)) for c in calls)
