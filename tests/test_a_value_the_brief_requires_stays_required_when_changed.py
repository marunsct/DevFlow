"""A value the brief requires stays required when a change would leave it empty (LF.2296).

Measured on one web run, a silent loss: the brief said a record "cannot be added without a title" and that its title
can be edited. The intake asked whether an edit may leave the title empty and answered "as the brief states it,
nothing added"; the architect built to that recorded answer ("Save stores the value exactly as typed, including an
empty value, because the brief states the rule for adding only and the recorded decision adds nothing"), the design
review and the revisions cited it, the acceptance suite allowed it and the product stored an empty title.

Now such a question is answered by the harness's rule on required values - in the intake, the decision log and the
answers the architect builds to - unless the brief itself lets the value be empty. Optional values, search boxes and
filters are never touched.
"""
from __future__ import annotations

import os
import re
from types import SimpleNamespace
from unittest import mock

import pytest

from app.agents import assumptions
from app.graph import specification_consistency

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

#: The measured brief's shape, in neutral words.
BRIEF = ("# Notes\n- Add a note with a title and a body. A note cannot be added without a title.\n"
         "- Edit a note's title.\n- Delete a note.\n- Search notes by a word; an empty search shows all notes.\n")
#: The measured question and the answer the intake gave it.
QUESTION = ("Can a note's title be edited to an empty value, and does the 'cannot be added without a title' rule also "
            "apply to saving an edit?")
NOTHING_ADDED = "as the brief states it, nothing added"


def test_the_architect_builds_to_the_rule_when_asked_whether_an_edit_may_empty_a_required_value(tmp_path, monkeypatch):
    from app.agents.product_manager import ProductManagerOutput
    from workflow_node_stubs import run_node

    intake = ProductManagerOutput(product_name="Notes", open_questions=[f"{QUESTION} -> assumed: {NOTHING_ADDED}"])
    with mock.patch.dict(os.environ, {"INTAKE_ASKS_FIRST": "on"}):
        seen = run_node(monkeypatch, tmp_path, "product_manager", answer=intake,
                        document=SimpleNamespace(text=BRIEF, source_path="brief.md", source_type="markdown",
                                                 truncated=False))
        told = assumptions.block({"decisions": seen.update["decisions"]})

    (line,) = [line for line in told.splitlines() if line.startswith("- Can a note's title")]
    assert "refused" in line and "empty" in line and "A note cannot be added without a title" in line
    assert NOTHING_ADDED not in line
    intake_document = (tmp_path / "docs" / "product_intake.md").read_text()
    assert NOTHING_ADDED not in intake_document and "stays required whenever it is changed" in intake_document


@pytest.mark.parametrize("question", [
    pytest.param(QUESTION, id="the measured question"),
    pytest.param("Is an empty title allowed when a note is updated?", id="an empty title on update"),
    pytest.param("May an edit save a title of only whitespace?", id="whitespace only"),
    pytest.param("Can a note be saved without a title after editing?", id="saved without one"),
])
def test_a_question_whether_a_change_may_empty_a_required_value_is_answered_by_the_rule(question):
    (answered,) = assumptions.with_required_values_kept([f"{question} -> assumed: {NOTHING_ADDED}"], BRIEF)

    assert answered.startswith(f"{question} -> assumed: The title is a value the brief requires")
    assert "refused exactly as a missing title is" in answered


@pytest.mark.parametrize("question, brief", [
    pytest.param("Can a note's body be edited to an empty value?", BRIEF, id="a value the brief does not require"),
    pytest.param("Does an empty search, after an edit, show every note?", BRIEF, id="a search box"),
    pytest.param("Is the title shown in bold after it is saved?", BRIEF, id="not about an empty value"),
    pytest.param(QUESTION, BRIEF + "- A title may be cleared when editing.\n", id="the brief lets it be emptied"),
    pytest.param(QUESTION, BRIEF.replace("cannot be added without a title", "has an optional title"),
                 id="the brief marks it optional"),
    pytest.param(QUESTION, BRIEF + "- `title_of(\"\")` returns `\"untitled\"`.\n",
                 id="the brief gives a result for a blank input"),
])
def test_other_questions_and_briefs_that_let_the_value_be_empty_keep_their_answer(question, brief):
    asked = f"{question} -> assumed: {NOTHING_ADDED}"

    assert assumptions.with_required_values_kept([asked], brief) == [asked]


@pytest.mark.parametrize("sentence, field", [
    pytest.param("A note cannot be added without a title.", "title", id="cannot be added without"),
    pytest.param("The title is required.", "title", id="is required"),
    pytest.param("Each entry requires a name.", "name", id="requires a"),
    pytest.param("The label must not be empty.", "label", id="must not be empty"),
])
def test_the_values_a_brief_requires_are_read_from_its_words(sentence, field):
    from app.graph.specification_consistency import values_the_brief_requires

    assert list(values_the_brief_requires(sentence)) == [field]


def test_the_answer_names_no_banned_word():
    answer = assumptions.REQUIRED_STAYS_REQUIRED.format(field="name", said="An entry cannot be saved without a name")

    assert not BANNED.search(answer)


@pytest.mark.parametrize("brief", [
    "- A title that is missing or empty is refused with 400 or 422, and nothing is stored.",
    "- An empty or missing title is rejected.",
])
def test_a_brief_that_refuses_the_value_missing_or_empty_requires_it(brief):
    """Measured on one run: the brief refused "a title that is missing or empty" and the intake still asked whether
    the rule applies to a replacement, answering "nothing added"."""
    question = "Does the missing-or-empty-title rule also apply to PUT /notes/{id}? -> as the brief states it"

    [answered] = assumptions.with_required_values_kept([question], brief)

    assert "it stays required whenever it is changed" in answered and "title" in specification_consistency.values_the_brief_requires(brief)


def test_a_value_that_shows_everything_when_left_empty_is_not_required():
    brief = "- A search term that is missing or empty lists every entry."

    assert specification_consistency.values_the_brief_requires(brief) == {}
