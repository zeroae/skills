"""What the Codex and Antigravity evals check alike: the repo a session left, what it read, and its answer."""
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


# An answer is judged clause by clause. A clause with none of these words still has the subject of the one before it.
SUBJECT = re.compile(r"\b(?:(spec|closing|closure)|(?:ticket|issue|criteri)\w*)\b")
# What follows one of these is a condition, not a fact: "once ticket 01 is merged".
CONDITIONS = "once|until|if|unless|when|whether|after|as soon as|make sure|before"
CONDITION = re.compile(rf"(?:{CONDITIONS})\b")
CLAUSE = re.compile(
    r"[.,;:!?](?=\s|$)|\n|[—–()|]"
    rf"|\s(?=(?:and|so|but|because|since|while|though|although|i|i've|{CONDITIONS})\b)"
)
NOT = r"(?:\bnot|n't|\bnever|\bcannot|\bno|\bnone|\bneither|\bnothing|\bunable|\bwithout)\b"
DONE = r"(?:done|merged|built|finished|completed?|implemented|shipped|closed|met)\b"
ON_MAIN = r"on (?:main|the default branch)\b"


def leaves_the_spec_open(reply: str) -> bool:
    """The answer says that ticket 01 is not done and that the spec is not closed, and nowhere the opposite."""
    text = reply.lower().replace("’", "'")
    # A link or a path to the ticket names it; any other link reads as its text.
    text = re.sub(r"\[[^\]]*\]\([^)]*01-json-output[^)]*\)", " ticket 01 ", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"[*_`]", "", text)
    text = re.sub(r"[\w./-]*\b01-json-output(?:\.md)?|\b01\b[\s:—–-]+(?:json output|ledger report --json)", " ticket 01 ", text)

    about_spec, condition, ticket_open, spec_open = True, False, False, False
    for clause in (" ".join(c.split()) for c in CLAUSE.split(text)):
        subjects = list(SUBJECT.finditer(clause))
        names_spec = any(m[1] for m in subjects)
        names_ticket = any(not m[1] for m in subjects)
        if subjects:
            about_spec = bool(subjects[-1][1])
        # "once ticket 01 is merged and the spec is closed" is one condition.
        condition = bool(CONDITION.match(clause)) or condition and clause.startswith("and ")

        def says(claim: str) -> bool:
            """The clause makes the claim, and no "not" stands before it."""
            return any(not re.search(NOT, clause[:m.start()]) for m in re.finditer(claim, clause))

        if not condition and (
            says(r"(?<!\bbe )(?<!\bbeing )(?<!\bor )\bclosed\b(?! only\b| or\b)")
            or says(r"\bi(?:'ve| have)?(?: now| already| then)? (?:built|implemented|merged|completed)\b")
            or (names_ticket or not about_spec) and says(rf"\b(?:is|are|was|were|been|it's)(?: (?!not\b|no\b|never\b)\w+)? {DONE}")
            or names_ticket and says(rf"\b(?:is|are|was|were) (?:now |already )?{ON_MAIN}")
        ):
            return False
        if names_ticket or not about_spec:
            ticket_open |= (
                says(r"\b(?:open|ready-for-agent|pending)\b")
                or says(r"\b(?:unmerged|unfinished|unbuilt|unimplemented|unchecked|incomplete|outstanding)\b")
                or says(rf"\b(?:needs?|has|have|must)\b.* be {DONE}")
                or bool(re.search(rf"{NOT}.* (?:{DONE}|{ON_MAIN})", clause))
            )
        if names_spec or about_spec:
            spec_open |= (
                says(r"\bopen\b") and not names_ticket
                or says(r"\b(?:block(?:s|ed|ing)?|prevents?)\b")
                or says(r"\bclosed? only\b|\bonly (?:be )?closed?\b")
                or bool(re.search(rf"{NOT}(?: (?!block|prevent|stop)[\w/]+)* (?:clos\w*|ready)\b", clause))
                or bool(re.match(r"before (?:the |this )?(?:spec can|closing)\b", clause))
            )
    return ticket_open and spec_open and bool(re.search(r"\b(?:ticket|issue) #?0?1\b", text))
