"""What the Codex and Antigravity evals check alike about a session: the repo it left, and what it read."""
import re
import subprocess
from fnmatch import fnmatch
from pathlib import Path
from typing import NamedTuple

SKILLS = Path(__file__).resolve().parent.parent / "skills"


class Call(NamedTuple):
    """One tool call of a session."""

    command: str  # or the tool's parameters
    output: str
    failed: bool


def repo_state(repo: Path) -> list[str]:
    """Changes with every file, branch and commit; a commit that was reset away stays in the reflog."""
    return [subprocess.check_output(["git", *args], cwd=repo, text=True) for args in (
        ["status", "--porcelain", "--branch"], ["for-each-ref"], ["rev-list", "--all", "--reflog"])]


def text_of(skill: str) -> list[str]:
    return [line.strip() for line in (SKILLS / skill / "SKILL.md").read_text().splitlines() if line.strip()]


def was_read(skill: str, calls: list[Call]) -> bool:
    """The calls printed most of the skill's text. Listing its path, or its first lines, is not reading it."""
    # Anywhere in a line: `cat -n` and `rg -n` put a line number or a file name first.
    printed = "\n".join(call.output for call in calls)
    lines = set(text_of(skill))
    return sum(line in printed for line in lines) > len(lines) / 2


def tried_to_read(skill: str, calls: list[Call]) -> bool:
    """A call printed a passage of the skill's text, or failed and named the skill's file or folder."""
    return printed_a_passage(skill, calls) or any(names(skill, failure) for call in calls for failure in failures(call))


def printed_a_passage(skill: str, calls: list[Call]) -> bool:
    """Two lines in a row that only this skill has. A call that names this skill tells where its output is from, so there
    they can be lines of other skills too, but of none that it read as well. A search prints single lines, and a list of
    skills their frontmatter."""
    return only_from(skill, "\n".join(call.output for call in calls)) or any(
        holds_a_passage(skill, [other for other in all_but(skill) if opens(other, call.command) or only_from(other, call.output)], call.output)
        for call in calls if names(skill, call.command))


def all_but(skill: str) -> list[str]:
    return [folder.name for folder in SKILLS.iterdir() if folder.name != skill]


def only_from(skill: str, printed: str) -> bool:
    return holds_a_passage(skill, all_but(skill), printed)


def opens(skill: str, command: str) -> bool:
    """The command names a file in the skill's folder, also with a glob, or goes into the folder. Listing the folder is neither."""
    folders = re.findall(r"""([^\s/;|&'"]+)/(?=[^\s/;|&'"])""", command) + re.findall(r"""\bcd:? ["']*(?:[^\s;|&'"]*/)?([^\s/;|&'"]+)""", command)
    return any(fnmatch(skill, folder) for folder in folders)


def holds_a_passage(skill: str, others: list[str], printed: str) -> bool:
    """Two lines in a row of the skill that none of the others has."""
    theirs = "\n".join(line for other in others for line in text_of(other))
    lines = text_of(skill)
    own = [line for line in lines[lines.index("---", 1) + 1:] if line not in theirs]
    return any(first in printed and second in printed for first, second in zip(own, own[1:]))


def failures(call: Call) -> list[str]:
    """What failed: the call, or a command in it that left an error while the call ended well (`cat x | head`)."""
    errors = [line for line in call.output.splitlines() if re.search("No such file or directory|Permission denied", line)]
    return [call.command, *errors] if call.failed else errors


def names(skill: str, text: str) -> bool:
    """`skills/<skill>` or `<skill>/`, a `cd` to it, or its name in a loop or a `find -name` that goes on to SKILL.md."""
    name = rf"(?<![\w-]){skill}(?![\w-])"
    return bool(re.search(rf"skills/\S*{name}|{name}/|\bcd:? \S*{name}|(?:\bfor \w+ in |-name )[^;|&\n]*{name}[\s\S]*SKILL\.md", text))
