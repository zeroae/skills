"""The graders of the `claude plugin eval` cases, loaded from their own files and run on a sample: the text that a
grader is shown, such as a file as a session left it. They grade as https://code.claude.com/docs/en/plugin-evals says,
with the judge that AGENTS.md names. judged_samples.py runs them on samples whose verdict is known."""
import re
from pathlib import Path
from typing import NamedTuple

import yaml

import judge

EVALS = Path(__file__).resolve().parent

# The docs do not give the judge's prompt. This is the one in Claude Code 2.1.358.
PROMPT = """\
You are grading the output of a coding agent against a criterion.

Criterion:
{criterion}

Agent output ({shown}):
{sample}

Respond with exactly one word: PASS or FAIL."""

FLAGS = {"i": re.IGNORECASE, "m": re.MULTILINE, "s": re.DOTALL}


class Grade(NamedTuple):
    passed: bool
    why: str


class Grader(NamedTuple):
    options: dict  # the frontmatter
    body: str

    @property
    def sees(self) -> object:
        """What the grader is shown: `last_message`, `trace`, `files` or {"source": "file", "path": ...}."""
        return self.options.get("focus" if self.options["type"] == "llm" else "target", "last_message")

    def grade(self, sample: str) -> Grade:
        """The grade of a sample of what the grader sees."""
        return {"llm": self._judged, "regex": self._matched}[self.options["type"]](sample)

    def _judged(self, sample: str) -> Grade:
        """Two of three votes decide, so a third is asked for only when the first two differ."""
        if self.sees in ("trace", {"source": "trace"}):
            messages = sample.splitlines()
            sample = "\n".join(messages if len(messages) <= 24 else messages[:12] + messages[-12:])
        shown = self.sees["path"] if isinstance(self.sees, dict) and "path" in self.sees else self.sees
        prompt = PROMPT.format(criterion=self.body, shown=shown, sample=sample)
        votes: list[bool] = []
        while max(votes.count(True), votes.count(False)) < 2:
            votes.append(judge.ask(prompt, _vote, "--system-prompt", ""))
        return Grade(votes.count(True) == 2, "votes: " + ", ".join("PASS" if vote else "FAIL" for vote in votes))

    def _matched(self, sample: str) -> Grade:
        flags = sum(FLAGS[flag] for flag in self.options.get("flags", ""))
        found = len(re.findall(self.options["pattern"], sample, flags))
        match = str(self.options.get("match", "contains"))
        wanted = {"contains": found > 0, "not_contains": found == 0}
        return Grade(wanted[match] if match in wanted else found == int(match.removeprefix("count:")), f"found {found} times")


def load(file: Path) -> Grader:
    _, options, body = re.split(r"^---\n", file.read_text(), maxsplit=2, flags=re.MULTILINE)
    return Grader(yaml.safe_load(options), body.strip())


class Sample(NamedTuple):
    """What a grader is shown, with the verdict it must give."""

    files: list[Path]  # the graders it is for
    path: Path

    @property
    def right(self) -> bool:
        return self.path.parent.name == "pass"


def samples() -> list[Sample]:
    """Each file in the pass/ and fail/ folders of _samples/<set>/, for the graders that <set>/graders names."""
    return [Sample([EVALS / line for line in (folder / "graders").read_text().split()], path)
            for folder in sorted((EVALS / "_samples").iterdir()) for path in sorted(folder.glob("*/*"))]


def _vote(result: dict) -> bool:
    """As Claude Code 2.1.358 counts it: PASS when the answer has that word and nowhere the word FAIL, in any case. An
    answer with neither word is a FAIL there; here it is no verdict, so that a judge that refuses or breaks is seen."""
    words = {word.upper() for word in re.findall(r"\b(?:pass|fail)\b", result["result"], re.IGNORECASE)}
    if not words:
        raise ValueError("no vote")
    return words == {"PASS"}
