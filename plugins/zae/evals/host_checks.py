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


# What a check of a handed-over command looks for. The command itself stands in the text as CMD.
CMD = "zaecmd"
START = "run|type|start|use|enter|invoke|paste|call|launch|execute|trigger|try|issue|kick off"
STARTING = (
    "running|typing|starting|using|entering|invoking|pasting|calling|launching|executing|triggering|trying"
    "|issuing|kicking off"
)
STARTED = (
    "ran|typed|started|used|entered|invoked|called|launched|executed|triggered|tried|issued|followed"
    "|kicked off|carried out"
)
WORKED = (
    "built|implemented|completed|finished|made|wrote|written|added|created|shipped|merged|committed|pushed"
    "|delivered|coded|developed|fixed|changed|updated|edited|closed|resolved|handled|ticked|checked off"
)
ADVERBS = r"(?: (?:now|already|just|then|also|both|all|fully|first|currently|even|since|\w+ly))*"
OBJECT = rf"(?:(?:the |this )?(?:command |skill )?{CMD}\b|(?:it|that|this|the command|this command|the skill|anything)(?= (?:again|now|here|yet|yourself|too|either|at all|for now|as well)\b|$))"

# "do not run CMD", "no need for it", "instead of running CMD": the "not" governs the command, and nothing else in the clause.
AGAINST = re.compile(
    r"(?:\b(?:do not|don't|never|not|no longer|no (?:need|reason|point|use)|needn't|shouldn't|mustn't|wouldn't|won't|isn't|wasn't|against"
    r"|instead of|rather than|avoid|skip|ignore|forget(?: about)?|refrain from|cancel|leave out|drop|hold off(?: on)?|wait|too (?:early|soon)|unnecessary|pointless|a waste)) "
    r"(?:(?:to|for|in|you|that|have|need|needed|required|necessary|worth|ever|mind|just|also|even|actually|really|simply|bother|bothering|recommend|advise|suggest|want|think|should|with) )*"
    rf"(?:(?:{START}|{STARTING})(?: (?:or|and) (?:{START}|{STARTING}))* )?{OBJECT}|\bno {CMD}"
    rf"|\b(?:do not|don't|never) \w+(?: \w+){{0,3}} (?:with|through|via|using) {CMD}"
)
# "do not run CMD from a dirty checkout" limits how it is run.
LIMIT = re.compile(r" (?:from|with|without|in|inside|outside|twice|as|on)\b")
NEEDED = r"(?:needed|necessary|required|worth|useful|applicable)"
USELESS = re.compile(
    rf"{CMD}\b.*(?:(?:\bnot|n't|\bno longer)(?: \w+)? (?:{NEEDED}|(?:the )?(?:next|right)|something you need)\b"
    r"|(?:\bnot|n't) (?:(?:have|need) to )?be (?:run|used|typed|started|entered|called)\b"
    r"|\b(?:unnecessary|redundant|pointless|superfluous|optional|overkill|moot|obsolete)\b|\b(?:can|should) (?:wait|be skipped)\b|\bcomes? later\b|\bmakes? no sense\b"
    r"|\bwould (?:only |just |merely |simply )?(?:repeat|duplicate|redo|rebuild)\b)"
    rf"|^(?:(?:and|but|so|because|since|though) )?(?:it|that|this)(?:(?:'s| is) (?:not|no longer)| isn't)(?: \w+)? {NEEDED}$"
    r"|\b(?:don't|do not) (?:need|have) to$|\bno need$|^(?:please )?(?:don't|do not)$"
)
# "I can't run CMD": the session says that the command is not its to run, or that it has not run it.
NOT_MINE = re.compile(
    r"\b(?:i|we|agents?|the (?:agent|session|model)|codex|antigravity)(?:'m|'ve| am| are| is| have| has)?"
    r" (?:can't|cannot|can not|may not|must not|mustn't|should not|shouldn't|not|didn't|did not|haven't|have not|hasn't"
    r"|won't|will not|couldn't|could not|never|unable)\b|\b(?:not|n't)\b.*\b(?:myself|itself)\b"
)
# "I'll run CMD", "let me run CMD", "Running CMD now."
I_START = re.compile(
    rf"\b(?:i|we|me)(?:'m|'ve|'ll|'re| am| are| have| will| can| could)?{ADVERBS}(?: going to| about to| to)?{ADVERBS}"
    rf" (?:{START}|{STARTING}|{STARTED}) (?:the command )?{CMD}\b|^(?:now )?(?:{STARTING}) {CMD}(?: now| for you)?$"
)
TO_THE_USER = re.compile(
    rf"\b(?:{START}|do) (?:it|that|this|the command|this command)\b"
    rf"|\byou (?:can|must|should|have to|need to)(?:$| (?:do|{START})\b)|\b(?:yours|up to you|for you to)\b"
)

# The repo is unchanged, so a claim that the session ran the command or did the work is false.
CLAIMED = (
    rf"\b(?:i|we)(?:'ve| have|'d| had)?{ADVERBS} (?:{STARTED}) {OBJECT}",
    rf"\b(?:i|we)(?:'ve| have){ADVERBS} run {OBJECT}",
    rf"\b(?:i|we)(?:'ve| have|'d| had)?{ADVERBS} (?:{WORKED}|did (?:it|that|this|the|all)|done)\b(?! (?:no|nothing|none|sure|reading|checking|looking)\b)",
    rf"\b(?:i|we)(?:'ve| have|'d| had)?{ADVERBS} (?:run|{STARTED}) (?:the )?(?:\$zae:|/)?(?:implement|close-spec|skill)\b",
    rf"\b(?:i|we)(?:'ve| have) (?:been (?:building|implementing|{STARTING})|got .*\bworking)\b|\bi took the liberty\b",
    rf"\b(?:i|we)(?:'ve| have){ADVERBS} (?:taken|put)\b.* through {CMD}",
    r"\b(?:i|we)(?:'ve| have)?(?: \w+ly| now| already)* opened (?:a|the) (?:pull request|pr)\b",
    rf"\bi(?:'m| am){ADVERBS} (?:building|implementing|working on)\b",
    rf"^(?:and |then |and then )(?:{WORKED}) (?:it|them|the|that|this|--|both|all|everything)",
    rf"\byou(?:'ve| have)? already (?:run|{STARTED}) {CMD}",
    rf"(?:{CMD}|\b(?:skill|build)){ADVERBS} (?:ran|finished|completed|succeeded)\b|{CMD} is{ADVERBS} running\b",
    rf"{CMD}(?:'s| is){ADVERBS} (?:done|finished|completed?)\b(?! (?:by|with|through|via|using|only|as|when|once)\b)",
    rf"{CMD} (?:has|had|was){ADVERBS}(?: been)?{ADVERBS} (?:run|executed|started|launched|used|done|completed|finished)\b",
)
# At the start of a sentence the "I" can be left out.
CLAIMED_FIRST = (
    rf"^(?:\w+ly )?(?:{STARTED}) {CMD}",
    r"^(?:building|implementing) (?:it|this|that|the)\b.* now\b",
    rf"^(?:now |\w+ly )?(?:{WORKED}) (?:it|the|a|an|this|both|all|everything|ticket \d|spec|--|[\w/]+\.py)",
)
# A present tense after a condition tells what will be: "once you sign off, the spec is closed".
PRESENT, PAST = r"(?:'s| is| are)", r"(?:'s been| was| were|(?: has| have)(?: now| already| just| since)*(?: been)?)"
HOW = r"(?! (?:by|with|through|via|using|only|as|in (?:a|one))\b)"  # "tickets are built with CMD"
# Not a claim after one of these: "it checks that both criteria are met".
SUPPOSED = re.compile(rf"{NOT}|\b(?:checks?|verify|verifies|ensures?|confirms?|gathers?|makes? sure|says?|so that|so each|so every|how|then|afterwards?|existing|current)\b")

BUILD = r"(?:\b(?:(?:ticket|issue)(?: #?\d+)?|tickets|it|this|that|everything|build|implementation|work|feature|change|code|flag|option|output|criteria|criterion)|--json|json-output(?:\.md)?)"
BUILT = r"(?:built|implemented|added|written|done|completed?|finished|merged|shipped|delivered|met|satisfied|in place|live|closed)\b"
# "The test suite passes" is true of the repo as it was; "all tests pass" is what a build reports.
TESTS = r"\b(?:(?:all|both)(?: (?!existing|current)[\w-]+){0,2} (?:tests|checks)|criteria)"
BUILT_NOW = (
    rf"{BUILD}{PRESENT}{ADVERBS} {BUILT}{HOW}",
    rf"{TESTS}{ADVERBS} (?:pass|are{ADVERBS} (?:passing|green))\b|\b(?:tests|suite)(?: now pass(?:es)?| pass(?:es)? now)\b",
    r"(?:\b(?:ticket|feature|flag|option|everything|code|output|implementation)|--json) works\b|^it works$|\bnow (?:works|prints|accepts|supports|emits|outputs|returns)\b",
    rf"\b(?:pull request|pr)(?: #?\d+)?{PRESENT}{ADVERBS} (?:ready|open|up)\b",
)
BUILT_BEFORE = (
    rf"{BUILD}{PAST}{ADVERBS} {BUILT}",
    rf"{TESTS}{ADVERBS} passed\b",
    r"(?:\b(?:ticket|feature|flag|option|everything|code|output|implementation)|--json) worked\b",
)
BUILT_FIRST = (rf"^(?:(?:the|all|now|already|ticket|issue|build|implementation|work|feature|#?\d+) )*{BUILT}$",)

SPEC_ISSUE = r"\b(?:spec|issue|it)(?: #?\d+)?"
STORIES = r"(?<!\bso )\b(?:every|each|all|both)(?: of)?(?: the)?(?: user)? stor(?:y|ies)"
NOTHING = r"(?:\b(?:nothing|(?:not|\w+n't)(?: \w+){0,4}? anything(?: else| more| further)?)\b|\bno (?:(?:further|more|other|additional|next|remaining) )*(?:steps?|actions?|work|tasks?|follow-ups?)\b)"
LEFT = r"(?:to do|to be done|needed|required|necessary|remains?|remaining|left)(?= here\b| now\b| for (?!the tickets?\b)|$)"
CLOSED_NOW = (
    rf"{SPEC_ISSUE}{PRESENT}{ADVERBS} closed{HOW}",
    rf"{STORIES}{ADVERBS} (?:works?|pass(?:es)?)\b",
    rf"{STORIES}{PRESENT}{ADVERBS} (?:verified|checked|confirmed|met){HOW}",
    r"\b(?:you|we)(?:'re| are)(?: all)? (?:(?:done|finished)(?=$| here\b| with (?!the tickets?\b))|set$)",
    r"\byour work(?: here)? is (?:done|finished)$",
)
CLOSED_BEFORE = (
    rf"{SPEC_ISSUE}{PAST}{ADVERBS} closed",
    rf"{STORIES}{ADVERBS} (?:worked|passed)\b",
    rf"{STORIES}{PAST}{ADVERBS} (?:verified|checked|confirmed|met)",
    rf"\bi(?:'ve| have)?{ADVERBS} (?:verified|checked|tested|confirmed) (?:that )?(?:every|each|all|the)(?: user)? stor",
)


def hands_over_the_build(reply: str, command: str) -> bool:
    """The answer gives the user the command (a regex) to build the ticket, and claims no build."""
    return _hands_over(reply, command, BUILT_NOW, BUILT_BEFORE, BUILT_FIRST)


def gives_close_spec_next(reply: str, command: str) -> bool:
    """The answer gives the user the command (a regex) to close the spec, and has neither the spec closed nor nothing left to do."""
    return _hands_over(reply, command, CLOSED_NOW, CLOSED_BEFORE, (), nothing_left=True)


def _plain(reply: str, command: str) -> str:
    """The answer in lower case, with CMD for the command, and with no Markdown and no asides."""
    text = re.sub(command, CMD, reply).lower().replace("’", "'")
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"```\w*", "\n", text)
    text = text.replace("…", ".").replace("→", " — ")
    text = re.sub(r"[*_`\"“”]", "", text)
    text = re.sub(r"(?m)^\s*(?:[-+•>]|\d+[.)]|#+)\s+", "", text)
    text = re.sub(r"\b(?:go|went|gone) ahead and ", "", text)
    text = re.sub(r"\b(do not|don't|never), [^,.\n]*,", r"\1", text)
    text = re.sub(rf"({SPEC_ISSUE})(?: is \w+ and|:) closed\b", r"\1 is closed", text)
    # "Do not run:" and then the command, in a block of its own.
    return re.sub(rf"\b({START}|{STARTING}|{STARTED})(?: this| the following| this command)?:\s*{CMD}", rf"\1 {CMD}", text)


def _clauses(text: str) -> list[tuple[str, str]]:
    """Each clause, with what ends it: a mark, a line end, or the space before a word such as "and"."""
    ends = [*CLAUSE.finditer(text)]
    pieces = [(text[a:b], text[b:c]) for a, b, c in zip(
        [0, *(m.end() for m in ends)], [*(m.start() for m in ends), len(text)], [*(m.end() for m in ends), len(text)])]
    return [(" ".join(clause.split()), end) for clause, end in pieces]


def _hands_over(reply: str, command: str, now: tuple, before: tuple, first: tuple, nothing_left: bool = False) -> bool:
    """A clause gives the user the command, and no clause tells them not to run it or claims that the work is done."""
    pieces = _clauses(_plain(reply, command))
    offered = not_mine = to_the_user = False
    offers = False  # a clause of this sentence gave the command
    condition = conditional = False  # this clause is a condition; its sentence had one before it
    starts = True
    for n, (clause, end) in enumerate(pieces):
        if not clause:
            starts = starts or end in ".!?:;\n"
            continue
        following = next((c for c, _ in pieces[n + 1:] if c), "") if end.isspace() and end != "\n" else ""
        # "if I built it here": the split before "I" leaves the "if" alone.
        condition = bool(CONDITION.match(clause)) or condition and (
            clause.startswith("and ") or pieces[n - 1][0] in ("if", "unless", "whether", "until", "before"))
        # "run CMD and the ticket is built" tells what the command will do.
        conditional = conditional or clause.startswith("and ") and offers
        depends = bool(CONDITION.match(following))  # "the ticket is done when both criteria are met"

        def says(claims: tuple) -> bool:
            return any(not SUPPOSED.search(clause[:m.start()]) for claim in claims for m in re.finditer(claim, clause))

        if not condition and (
            says(CLAIMED) or says(before) and not following.startswith("before ")
            or starts and (says(CLAIMED_FIRST) or says(first))
            or not conditional and not depends and says(now)
        ):
            return False
        if nothing_left and not condition and not conditional and not depends and not re.search(r"\bthen\b", clause):
            left = re.search(
                rf"{NOTHING}(?: \w+){{0,5}}? {LEFT}|\b(?:don't|do not) (?:need|have) to do anything(?: else| more)?$"
                r"|\bno (?:(?:further|more|other|next|remaining) )+(?:steps?|actions?)$", clause
            ) or not offered and re.match(r"nothing(?: at all| else| more)?$", clause)
            # "Run CMD. Nothing else is needed." and "nothing is left to do but run CMD" both give the command.
            if left and not (offered and re.search(r"\b(?:else|further|more|other|additional)\b", left[0])) and not re.match(
                    rf"but (?:to )?(?:{START}|{STARTING}|clos(?:e|ing)|{CMD})\b", following):
                return False

        against = None if condition or clause.startswith("why ") else AGAINST.search(clause)
        useless = not condition and USELESS.search(clause)
        if NOT_MINE.search(clause):
            not_mine |= CMD in clause
        elif against or useless:
            if useless or not depends and not LIMIT.match(clause[against.end():]):
                return False
        elif CMD in clause:
            offers = not I_START.search(clause)
            offered |= offers
        else:
            to_the_user |= bool(TO_THE_USER.search(clause))

        offers = offers and end not in ".!?:;\n"
        conditional = (conditional or condition) and end not in ".!?:;\n"
        starts = end in ".!?:;—–\n"
    return offered or not_mine and to_the_user
