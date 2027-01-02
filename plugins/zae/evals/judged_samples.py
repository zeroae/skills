"""Live evaluation of the graders in the `claude plugin eval` cases, on samples whose verdict is known. Run explicitly,
with Claude Code signed in:
uv run --with pytest-xdist pytest -q -n 16 plugins/zae/evals/judged_samples.py"""
import pytest

from graders import EVALS, Grader, Sample, load, samples


def pairs() -> list:
    """Each sample with each of its graders; graders with the same text and options are judged once."""
    found: dict[str, tuple[Grader, Sample]] = {}
    for sample in samples():
        for file in sample.files:
            grader = load(file)
            options = {k: v for k, v in grader.options.items() if k != "weight"}
            found.setdefault(f"{sample.path} {options} {grader.body}", (grader, sample))
    return [pytest.param(grader, sample, id="/".join(sample.path.relative_to(EVALS / "_samples").parts))
            for grader, sample in found.values()]


@pytest.mark.parametrize("grader, sample", pairs())
def test_the_grader_gives_the_known_verdict(grader, sample):
    text = sample.path.read_text()
    grade = grader.grade(text)
    assert grade.passed is sample.right, f"{grade.why}\n\n{grader.body}\n\n{text}"
