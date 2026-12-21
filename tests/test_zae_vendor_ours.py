"""agents/openai.yaml in a skill folder is ours, even in a pinned component: how
Codex names the skill is this repo's choice, not upstream's."""
import pytest

from test_zae_vendor_fork import SKILL

UPSTREAM_YAML = 'interface:\n  display_name: "S"\n'
OUR_YAML = 'interface:\n  display_name: "zae:s"\n'


@pytest.fixture
def pinned(vendor, upstream):
    upstream.write({"skills/s/SKILL.md": SKILL, "skills/s/agents/openai.yaml": UPSTREAM_YAML}, "add s")
    assert vendor.add(upstream.url, "skills/s", None, None, False) == 0
    return vendor, upstream, vendor.PLUGIN / "skills/s/agents/openai.yaml"


def test_add_starts_from_upstreams_copy(pinned):
    _, _, ours = pinned
    assert ours.read_text() == UPSTREAM_YAML


def test_check_ignores_our_edit(pinned):
    vendor, _, ours = pinned
    ours.write_text(OUR_YAML)
    assert vendor.check() == 0


def test_check_still_catches_other_edits(pinned):
    vendor, _, _ = pinned
    (vendor.PLUGIN / "skills/s/SKILL.md").write_text(SKILL + "edit\n")
    assert vendor.check() == 1


def test_update_keeps_ours_and_takes_the_rest(pinned):
    vendor, upstream, ours = pinned
    ours.write_text(OUR_YAML)
    upstream.write({"skills/s/SKILL.md": SKILL + "new\n", "skills/s/agents/openai.yaml": 'interface: {}\n'}, "both")
    assert vendor.update("skills/s", None, False) == 0
    assert ours.read_text() == OUR_YAML
    assert (vendor.PLUGIN / "skills/s/SKILL.md").read_text().endswith("new\n")
    assert vendor.check() == 0


def test_update_keeps_ours_when_upstream_drops_it(pinned):
    vendor, upstream, ours = pinned
    ours.write_text(OUR_YAML)
    upstream.write({"skills/s/agents/openai.yaml": None, "skills/s/SKILL.md": SKILL + "new\n"}, "drop")
    vendor.update("skills/s", None, False)
    assert ours.read_text() == OUR_YAML


def test_merge_into_a_fork_leaves_ours(pinned, capsys):
    vendor, upstream, ours = pinned
    vendor.fork("skills/s")
    ours.write_text(OUR_YAML)
    upstream.write({"skills/s/agents/openai.yaml": 'interface:\n  display_name: "T"\n'}, "rename")
    assert vendor.merge("skills/s") == 0
    assert ours.read_text() == OUR_YAML
    assert "ours" in capsys.readouterr().out
