"""The documented `claude plugin eval` commands: each names the judge to use."""
import re
import shlex
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent


def eval_commands(doc: str) -> list[list[str]]:
    blocks = re.findall(r"^```bash\n(.*?)^```", (REPO / doc).read_text(), re.M | re.S)
    commands = [
        shlex.split(line)
        for block in blocks
        for line in block.replace("\\\n", " ").splitlines()
        if "claude plugin eval plugins/zae" in line
    ]
    assert commands, f"{doc} documents no eval command"
    return commands


@pytest.mark.parametrize("doc", ["AGENTS.md", "plugins/zae/README.md"])
def test_the_documented_eval_command_has_sonnet_judge(doc):
    # The default judge, Haiku, fails right answers that end with an offer.
    for command in eval_commands(doc):
        assert "--judge-model" in command, command
        assert command[command.index("--judge-model") + 1] == "sonnet", command
