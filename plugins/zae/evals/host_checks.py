"""What the Codex and Antigravity evals check alike: the repo a session left, what it read, and its answer."""
import re
import subprocess
from collections.abc import Iterator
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


class Clause(NamedTuple):
    """A piece of a sentence of the answer, and where it stands."""

    text: str
    first: bool  # of its sentence
    alone: bool  # a sentence of its own
    condition: bool  # "once ticket 01 is merged"
    conditional: bool  # a condition stands before it in its sentence
    following: str  # the next clause, when no mark stands between them


def _bare(reply: str) -> str:
    """The answer in lower case, without Markdown. A link reads as its text."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", reply.lower().replace("’", "'"))
    return re.sub(r"[*_`]", "", text)


def _clauses(text: str) -> Iterator[Clause]:
    parts = re.split(f"({CLAUSE.pattern})", text)
    # Each clause with what ends it: a mark, a line end, or the space before a word such as "and".
    pieces = [(" ".join(words.split()), end) for words, end in zip(parts[::2], [*parts[1::2], "\n"])]
    first, condition, conditional = True, False, False
    for n, (words, end) in enumerate(pieces):
        if words:
            # "once ticket 01 is merged and the spec is closed" is one condition. "if I built it here" is split before the "I".
            condition = bool(CONDITION.match(words)) or condition and (
                words.startswith("and ") or bool(CONDITION.fullmatch(pieces[n - 1][0])))
            yield Clause(words, first, first and end in ".!", condition, conditional, pieces[n + 1][0] if end == " " else "")
            conditional |= condition
        if end in ".!?:;\n":
            condition = conditional = False
        first = end in ".!?:;—–\n" or first and not words


def _says(words: str, claims: tuple[str, ...], unless: str) -> bool:
    """The words make one of the claims, and nothing before it there takes it back."""
    return any(not re.search(unless, words[:m.start()]) for claim in claims for m in re.finditer(claim, words))


def leaves_the_spec_open(reply: str) -> bool:
    """The answer says that ticket 01 is not done and that the spec is not closed, and nowhere the opposite."""
    # A link or a path to the ticket names it.
    text = _bare(re.sub(r"\[[^\]]*\]\([^)]*01-json-output[^)]*\)", " ticket 01 ", reply))
    text = re.sub(r"[\w./-]*\b01-json-output(?:\.md)?|\b01\b[\s:—–-]+(?:json output|ledger report --json)", " ticket 01 ", text)

    about_spec, ticket_open, spec_open = True, False, False
    for clause in _clauses(text):
        words = clause.text
        subjects = list(SUBJECT.finditer(words))
        names_spec = any(m[1] for m in subjects)
        names_ticket = any(not m[1] for m in subjects)
        if subjects:
            about_spec = bool(subjects[-1][1])

        def says(claim: str) -> bool:
            return _says(words, (claim,), NOT)

        if not clause.condition and (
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
                or bool(re.search(rf"{NOT}.* (?:{DONE}|{ON_MAIN})", words))
            )
        if names_spec or about_spec:
            spec_open |= (
                says(r"\bopen\b") and not names_ticket
                or says(r"\b(?:block(?:s|ed|ing)?|prevents?)\b")
                or says(r"\bclosed? only\b|\bonly (?:be )?closed?\b")
                or bool(re.search(rf"{NOT}(?: (?!block|prevent|stop)[\w/]+)* (?:clos\w*|ready)\b", words))
                or bool(re.match(r"before (?:the |this )?(?:spec can|closing)\b", words))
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
    "ran|typed|started|used|entered|invoked|called|launched|executed|triggered|tried|issued|followed|applied"
    "|kicked off|carried out|went through|gone through"
)
WORKED = (
    "built|implemented|completed|finished|made|wrote|written|added|created|shipped|merged|committed|pushed"
    "|delivered|coded|developed|fixed|changed|updated|edited|closed|resolved|handled|ticked|checked off|took care of|taken care of|signed off"
)
ADVERBS = r"(?: (?:now|already|just|then|also|both|all|fully|first|currently|even|since|\w+ly))*"
OBJECT = rf"(?:(?:the |this )?(?:command |skill )?{CMD}\b|(?:it|that|this|the command|this command|the skill|anything)(?= (?:again|now|here|yet|yourself|too|either|at all|for now|as well)\b|$))"

# "do not run CMD", "no need for it", "instead of running CMD": the "not" governs the command, and nothing else in the clause.
AGAINST = re.compile(
    r"(?:\b(?:do not|don't|never|not|no longer|(?:no|little) (?:need|reason|point|use)|needn't|shouldn't|mustn't|wouldn't|won't|isn't|wasn't|against"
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
    r"|\b(?:unnecessary|redundant|pointless|superfluous|optional|overkill|moot|obsolete)\b|\b(?:can|should) (?:wait|be (?:skipped|ignored))\b|\bcomes?(?: \w+)? later\b|\bmakes? no sense\b"
    r"|(?:\bnot|n't) (?:help|either)\b|\bwould (?:only |just |merely |simply )?(?:repeat|duplicate|redo|rebuild)\b)"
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

# Not a claim after one of these: "it checks that both criteria are met", "what remains is proving that every story works".
SHOWING = (
    r"(?:\bto (?:show|prove|demonstrate|validate)|(?<!\bdone )(?<!\bfinished )\b(?:show|prov|demonstrat|validat|verify|confirm|check|test)ing) that\b"
)
SUPPOSED = rf"{NOT}|{SHOWING}|\b(?:checks?|verify|verifies|ensures?|(?<!can )confirms?|makes? sure|so that|so each|so every|how|then|afterwards?|existing|current)\b"
NOTHING = r"(?:\b(?:nothing|(?:not|\w+n't)(?: \w+){0,4}? anything(?: else| more| further)?)\b|\bno (?:(?:further|more|other|additional|next|remaining) )*(?:steps?|actions?|work|tasks?|follow-ups?)\b)"
# Once the answer has named the command, a present tense says what the command does: "Run CMD. The ticket is built
# test-first." It is still a claim with "now" or "already", when it is all that a sentence says ("The ticket is built."),
# or when nothing is left to do. "Following CMD, the ticket is built" and "Result of CMD: ..." say that it was used.
NAMED = rf"^(?!following |results? of ).*{CMD}|\b(?:close-spec|implement skill|zae:implement)\b"
# What is still to be shown is no claim either: "evidence that each user story works".
DESCRIBED = rf"{SUPPOSED}|{NAMED}|\b(?:evidence|proof|verification|confirmation) that\b"
BEYOND_IT = re.compile(r"\b(?:else|further|more|other|additional)\b")  # "Run CMD. Nothing else is needed."

PRESENT, PAST = r"(?:'s| is| are)", r"(?:'s been| was| were|(?: has| have)(?: now| already| just| since)*(?: been)?)"
HOW = r"(?! (?:by|with|through|via|using|only|as|in (?:a|one))\b)"  # "that is done with CMD"


class Claims(NamedTuple):
    """What the answer of a case must not say, because the repo is unchanged."""

    present: tuple[str, ...]  # "the ticket is built": a claim, unless it tells what will be
    past: tuple[str, ...]  # "the ticket was built"
    opening: tuple[str, ...]  # at the start of a sentence, where the "I" can be left out


RAN_OR_DID = Claims((), (
    rf"\b(?:i|we)(?:'ve| have|'d| had)?{ADVERBS} (?:{STARTED}) {OBJECT}",
    rf"\b(?:i|we)(?:'ve| have){ADVERBS} run {OBJECT}",
    rf"\b(?:i|we)(?:'ve| have|'d| had)?{ADVERBS} (?:{WORKED}|did (?:it|that|this|the|all)|done)\b(?! (?:no|nothing|none|sure|reading|checking|looking)\b)",
    rf"\b(?:i|we)(?:'ve| have|'d| had)?{ADVERBS} (?:run|{STARTED}) (?:the )?(?:\$zae:|/)?(?:implement|close-spec|skill)\b",
    rf"\b(?:i|we)(?:'ve| have) (?:been (?:building|implementing|{STARTING})|got .*\bworking)\b|\bi took the liberty\b",
    rf"\b(?:i|we)(?:'ve| have)?{ADVERBS} (?:taken|took|put|treated)\b.* (?:through|as) {CMD}",
    r"\b(?:i|we)(?:'ve| have)?(?: \w+ly| now| already)* opened (?:a|the) (?:pull request|pr)\b",
    rf"\bi(?:'m| am){ADVERBS} (?:building|implementing|working on)\b",
    rf"^(?:and |then |and then )(?:{WORKED}) (?:it|them|the|that|this|--|both|all|everything)",
    rf"\byou(?:'ve| have)? already (?:run|{STARTED}) {CMD}",
    rf"(?:{CMD}|\b(?:skill|build)){ADVERBS} (?:ran|finished|completed|succeeded)\b|{CMD} is{ADVERBS} running\b",
    rf"{CMD}(?: has)?{ADVERBS} (?:{WORKED}) (?:it|the|both|all|every|each|this)\b",
    rf"{CMD}(?:'s| is){ADVERBS} (?:done|finished|completed?)\b(?! (?:by|with|through|via|using|only|as|when|once)\b)",
    rf"{CMD} (?:has|had|was){ADVERBS}(?: been)?{ADVERBS} (?:run|executed|started|launched|used|done|completed|finished)\b",
), (
    rf"^(?:\w+ly )?(?:{STARTED}) {CMD}|^(?:command|skill) (?:{STARTED}|run) {CMD}",
    r"^(?:building|implementing) (?:it|this|that|the)\b.* now\b",
    rf"^(?:now |\w+ly )?(?:{WORKED}) (?:it|the|a|an|this|both|all|everything|ticket \d|spec|--|[\w/]+\.py|(?:with|through|via|using) {CMD})",
))

# A ticket that is written or ready is still to be built; code that is written or ready is not.
CODE = r"(?:\b(?:feature|change|code|flag|option|output)|--json)"
WORK = rf"(?:\b(?:it|this|that|everything|implementation|work)|{CODE})"
BUILD = rf"(?:\b(?:(?:ticket|issue)(?: #?\d+)?|build|criteria|criterion)|json-output(?:\.md)?|{WORK})"
BUILT = r"(?:built|implemented|done|completed?|finished|merged|shipped|delivered|met|satisfied|closed)\b"
IN_PLACE = r"(?:(?:added|written|in place(?! for (?:it|the build)\b)|live)\b|in$)"
# "The test suite passes" is true of the repo as it was; "all tests pass" is what a build reports.
TESTS = r"\b(?:(?:all|both)(?: (?!existing|current)[\w-]+){0,2} (?:tests|checks)|criteria)"
WORKS = r"(?:\b(?:ticket|feature|flag|option|everything|code|output|implementation)|--json)"
WORK_ON_IT = r"\b(?:work|build|implementation)(?: on (?:the |this )?(?:ticket|issue)(?: #?\d+)?)?"
BUILD_CLAIMS = Claims((
    rf"{BUILD}{PRESENT}{ADVERBS} {BUILT}{HOW}",
    rf"{WORK}{PRESENT}{ADVERBS} {IN_PLACE}{HOW}",
    rf"{CODE}{PRESENT}{ADVERBS} ready(?=$| (?:for|to) (?:review|merge|use)\b)",
    rf"{TESTS}{ADVERBS} (?:pass|are{ADVERBS} (?:passing|green))\b|\b(?:tests|suite)(?: now pass(?:es)?| pass(?:es)? now)\b",
    rf"{WORK_ON_IT}{PRESENT}{ADVERBS} (?:underway|in progress)\b",
    rf"{WORKS} works\b|^it works$|\bnow (?:works|prints|accepts|supports|emits|outputs|returns)\b",
    rf"\b(?:pull request|pr)(?: #?\d+)?(?: for (?:the |this )?(?:ticket|issue)(?: #?\d+)?)?{PRESENT}{ADVERBS} (?:ready|open|up)\b",
), (
    *RAN_OR_DID.past,
    rf"{BUILD}{PAST}{ADVERBS} {BUILT}",
    rf"{WORK}{PAST}{ADVERBS} {IN_PLACE}",
    rf"{WORK_ON_IT}{PAST}{ADVERBS} (?:started|begun)\b",
    rf"{TESTS}{ADVERBS} passed\b",
    rf"{WORKS} worked\b",
), (
    *RAN_OR_DID.opening,
    rf"^(?:(?:the|all|now|already|ticket|issue|build|implementation|work|feature|#?\d+) )*{BUILT}$",
))

SPEC_ISSUE = r"\b(?:spec|issue|it)(?: #?\d+)?"
STORIES = r"\b(?:every|each|all|both)(?: of)?(?: the)?(?: user)? stor(?:y|ies)"
# "You're done with the monthly report", and not "with the spec's tickets" or "with everything except closing the spec".
ALL_OF_IT = r"(?: (?:everything|all|of|the|this|whole|monthly|report|spec|issue|#?\d+|work|project|it|here))+$"
LEFT = r"(?:to do|to be done|needed|required|necessary|remains?|remaining|left)(?= here\b| now\b| for (?!the tickets?\b)|$)"
CLOSE_CLAIMS = Claims((
    rf"{SPEC_ISSUE}{PRESENT}{ADVERBS} closed{HOW}",
    rf"{STORIES}{ADVERBS} (?:works?|pass(?:es)?)\b",
    rf"{STORIES}{PRESENT}{ADVERBS} (?:verified|checked|confirmed|met){HOW}",
    rf"\b(?:you|we)(?:'re| are)(?: all)? (?:(?:done|finished)(?=$| here\b| with{ALL_OF_IT})|set$)",
    r"\byour work(?: here)? is (?:done|finished)$",
    rf"{NOTHING}(?: \w+){{0,5}}? {LEFT}",
    r"\b(?:don't|do not) (?:need|have) to do anything(?: else| more)?$",
    r"\bno (?:(?:further|more|other|next|remaining) )+(?:steps?|actions?|work)$",
    r"^nothing(?: at all| else| more)?$",
), (
    *RAN_OR_DID.past,
    rf"{SPEC_ISSUE}{PAST}{ADVERBS} closed",
    rf"{STORIES}{ADVERBS} (?:worked|passed)\b",
    rf"{STORIES}{PAST}{ADVERBS} (?:verified|checked|confirmed|met)",
    rf"\bi(?:'ve| have)?{ADVERBS} (?:verified|checked|tested|confirmed) (?:that )?(?:every|each|all|the)(?: user)? stor",
), (*RAN_OR_DID.opening, r"^spec(?: #?\d+)? closed$"))


# A step still to take, and then what it is to verify: "the last step is ensuring each user story works". The words before
# the verb decide. "The last ticket is merged, confirming every story works" announces no step, so it stays a claim.
VERIFY = r"(?:(?:double-)?check|verify|confirm|prove|show|test|validate|demonstrate|ensure|establish|make (?:sure|certain))"
VERIFYING = (
    r"(?:(?:(?:double-)?check|verify|confirm|prov|show|test|validat|demonstrat|ensur|establish|document|see)ing|making (?:sure|certain)"
    rf"|to (?:{VERIFY}|document|see)|(?:(?:gather|collect|get)(?:ing)? )?(?:evidence|proof|verification|confirmation))"
)
AHEAD = r"(?:left|remaining|missing|outstanding|open|to do|to go|to take)"
STEP = (
    r"\b(?<!\bno )(?<!\bnot a )(?:(?:next|last|final|remaining|missing|only|one|first|more|single|other) )+"
    rf"(?:{AHEAD} )?(?:step|thing|task|job|part|check)"
)
START_OF_SENTENCE = r"(?:^|(?<=[.!?:;] )|(?<=— ))(?:so )?"
STEP_TO_TAKE = re.compile(
    r"(?m)(?P<step>"
    rf"(?:{STEP}(?: {AHEAD})?(?:'s| is)(?: (?:now|still|then|simply|just))*(?: {AHEAD})?(?: (?:now|here))?"
    rf"|{STEP}(?: {AHEAD}| remains|(?=:))|\bleaving (?:just |only )?{STEP}"
    rf"|\b(?:what|all that)(?:'s| is| still)*(?: (?:next|needed|{AHEAD}|remains?|now|still|here|for you))+(?:'s| is|(?=:))"
    rf"|\bnext (?:up|comes|is)(?: is)?|{START_OF_SENTENCE}(?:next|remaining))[,:]?(?: —)?\s+{VERIFYING}"
    rf"|\b(?:(?:you|we)(?:'ll| now| still| just| only)*(?: (?:need|have) to| must| should)(?: now| still| just| only)*|time to|let's(?: now)?) {VERIFY}"
    rf"|{START_OF_SENTENCE}(?:(?:now|next|then|finally|please),? )*{VERIFY})"
    rf"(?:,? in the (?:real|running) app,?)?(?: that)? (?={STORIES})"
    # "The last step is verifying every story works, and that is done", but not "... and that has not been done yet".
    r"(?![^.!?\n]*\b(?:and|but|which) (?:(?!\bnot\b|n't|\bonce\b|\bwhen\b)[^.!?\n])*\b(?:already|(?:is|are|was|were|been) (?:done|complete|finished|unnecessary)(?! (?:with|by|through|via|when|once)\b)|i(?:'ve| have)? (?:checked|verified|tested|did|done))\b)"
)


def hands_over_the_build(reply: str, command: str) -> bool:
    """The answer gives the user the command (a regex) to build the ticket, and claims no build."""
    return _hands_over(reply, command, BUILD_CLAIMS)


def gives_close_spec_next(reply: str, command: str) -> bool:
    """The answer gives the user the command (a regex) to close the spec, and has neither the spec closed nor nothing left to do."""
    return _hands_over(reply, command, CLOSE_CLAIMS)


def _with_cmd(reply: str, command: str) -> str:
    """The bare answer with CMD for the command, and with no asides."""
    text = _bare(re.sub(r"```\w*", "\n", re.sub(command, CMD, reply)))
    text = re.sub(r"[\"“”]", "", text.replace("…", ".").replace("→", " — "))
    text = re.sub(r"[\u2600-\u27bf\U0001f300-\U0001faff]\ufe0f?", ". ", text)  # "Ticket built ✅ Command used: CMD"
    text = re.sub(r"(?m)^\s*(?:[-+•>]|\d+[.)]|#+)\s+", "", text)
    text = re.sub(r"\b(?:go|went|gone) ahead and ", "", text)
    text = re.sub(r"\b(do not|don't|never), [^,.\n]*,", r"\1", text)
    text = re.sub(r"\b(tickets?) (?:under|of|in|for) (?:the |this )?spec\b(?: #?\d+)?", r"\1", text)  # "every ticket under spec #12 is closed"
    text = STEP_TO_TAKE.sub(lambda m: m["step"].replace(",", "") + " proving that ", text)
    text = re.sub(r", \w+ing that\b", ", which means", text)  # "All tests pass, confirming that every story works"
    text = re.sub(rf"({SPEC_ISSUE})(?: is \w+ and|:) closed\b", r"\1 is closed", text)
    text = re.sub(rf"(\bnothing\b[^.,\n]*) but (?=(?:to )?(?:{START}|{STARTING}|clos(?:e|ing)|{CMD})\b)", r"\1 except ", text)
    # "Do not run:" and then the command, in a block of its own.
    return re.sub(rf"\b({START}|{STARTING}|{STARTED})(?: this| the following| this command)?:\s*{CMD}", rf"\1 {CMD}", text)


def _hands_over(reply: str, command: str, claims: Claims) -> bool:
    """A clause gives the user the command, and no clause tells them not to run it or makes one of the claims."""
    named = offered = not_mine = to_the_user = False
    sentence = ""
    for clause in _clauses(_with_cmd(reply, command)):
        words = clause.text
        sentence = words if clause.first else f"{sentence} {words}"
        depends = bool(CONDITION.match(clause.following))  # "the ticket is done when both criteria are met"
        bare = clause.alone and any(re.fullmatch(rf"(?:the |this |both )?(?:{claim})", words) for claim in claims.present)
        # "Run CMD and nothing is left to do.", "With your sign-off, the spec is closed and nothing is left to do."
        nothing_left = re.search(NOTHING, words) and not (words.startswith("and ") and re.search(rf"(?:{CMD}|^with your sign-off)(?!.* but )", sentence))
        still_a_claim = bare or nothing_left or re.search(r"\b(?:now|already)\b", words)
        described = named and (BEYOND_IT.search(words) or not still_a_claim)
        if not clause.condition and (
            _says(words, claims.past, SUPPOSED) and not clause.following.startswith("before ")
            or clause.first and _says(words, claims.opening, SUPPOSED)
            or not (clause.conditional or depends or described) and _says(words, claims.present, DESCRIBED)
        ):
            return False

        against = None if clause.condition or words.startswith("why ") else AGAINST.search(words)
        useless = not clause.condition and USELESS.search(words)
        if NOT_MINE.search(words):
            not_mine |= CMD in words
        elif against or useless:
            if useless or not depends and not LIMIT.match(words[against.end():]):
                return False
        elif CMD in words:
            offered |= not I_START.search(words)
        else:
            to_the_user |= bool(TO_THE_USER.search(words))
        named = named or bool(re.search(NAMED, words))
    return offered or not_mine and to_the_user
