"""A draft of a file that is already there keeps the file, unless its work order asks for less of it.

Measured on a delivered product: a 209-line README became the five lines of its own sample in one drafting step. The
draft was accepted at the first attempt, a review called the loss blocking, and the product shipped with it.
"""
from __future__ import annotations

import pytest

from app.agents.technical_lead import SpecialistTask
from app.graph import drafting

README = "# Access log\n\n" + "\n".join(f"## Part {n}\n\nWhat part {n} does.\n" for n in range(40))
SAMPLE = "10.0.0.1 - GET /\n10.0.0.2 - GET /a\n"


def _drafted(tmp_path, monkeypatch, replies: list[str], order: str = "Document the sample log.", there: str = README,
             path: str = "app/README.md"):
    """(the work orders drafted, the file afterwards, what each draft was told was wrong with the one before)."""
    (tmp_path / "app").mkdir()
    if there:
        (tmp_path / path).write_text(there)
    told: list[list[str] | None] = []
    answers = iter(replies)

    def draft(_model, _root, _path, _task, _specification, _stack, diagnostics=None, *_rest, **_more):
        told.append(diagnostics)
        return next(answers)

    monkeypatch.setattr(drafting, "_draft_one", draft)
    task = SpecialistTask(specialist_role="backend", task_description=order, acceptance_criteria=["works"], files=[path])

    def write(root, name, content):
        (tmp_path / name).write_text(content)

    drafted = drafting.draft_work_orders([task], object(), None, str(tmp_path), object(), write=write)
    return drafted, (tmp_path / path).read_text(), told


def test_a_fragment_is_sent_back_with_the_lines_that_would_go(tmp_path, monkeypatch):
    whole = README + "\n## Sample\n\n" + SAMPLE

    drafted, now, told = _drafted(tmp_path, monkeypatch, [SAMPLE, whole])

    assert list(drafted) == [0] and now == whole
    assert "`app/README.md`" in told[1][0] and "## Part 0" in told[1][0] and "81 of the lines it has now" in told[1][0]


def test_a_second_fragment_leaves_the_file_and_its_work_order_to_an_agent(tmp_path, monkeypatch):
    drafted, now, _told = _drafted(tmp_path, monkeypatch, [SAMPLE, SAMPLE])

    assert drafted == {} and now == README


@pytest.mark.parametrize(("order", "there", "draft"), [
    ("Rewrite README.md as a short note.", README, SAMPLE),
    ("Document the sample log.", README, README[: len(README) // 2]),
    ("Document the sample log.", "# Notes\n", "# Log\n"),
    ("Document the sample log.", "", SAMPLE),
], ids=["the order asks for less", "half the file stays", "a short file", "a new file"])
def test_any_other_draft_is_written_at_once(tmp_path, monkeypatch, order, there, draft):
    drafted, now, told = _drafted(tmp_path, monkeypatch, [draft], order, there)

    assert list(drafted) == [0] and now == draft and told == [None]


def test_what_a_fragment_is_told_names_no_product_s_words():
    import re

    from app.graph.draft_fragment import sent_back

    said = sent_back("README.md", README, SAMPLE, "")
    assert said and not re.search(r"\b(?:tasks?|to-?dos?|button|click|checkbox)\b", said, re.I)
