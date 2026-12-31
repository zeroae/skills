"""The issue tracker reference: its commands show what the skills ask of them."""
import re
from pathlib import Path

DOC = Path(__file__).resolve().parent.parent / "plugins/zae/references/issue-tracker.md"


def test_reading_an_issue_shows_who_it_is_assigned_to():
    # implement and implement-spec stop at a ticket someone else is assigned to.
    text = DOC.read_text()
    for operation in ("Read an issue", "List issues"):
        command = re.search(rf"\*\*{operation}\*\*: `(gh issue .*?)`", text).group(1)
        fields, _, jq = command.partition("--json ")[2].partition(" --jq ")
        assert "assignees" in fields, command
        assert not jq or "assignees" in jq, command
