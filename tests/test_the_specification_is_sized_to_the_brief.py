"""With `SPECIFICATION_SIZED_TO_THE_BRIEF` on, a brief inside the measured envelope gets a specification sized to it
(Fable review 2026-12-09, S10).

Measured over five delivered products of the small briefs: 16,000 to 22,000 words of specification for 45 to 425 lines
of code, and its length produced most of the "says opposite things" notes the reviews raised.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

import pytest

from workflow_nodes import a_specification, an_architect, an_architect_state, an_architecture_review

SWITCH = "SPECIFICATION_SIZED_TO_THE_BRIEF"
BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

BRIEF = """# Text helpers

A small library of text helpers.

## Acceptance criteria
- word_count counts the words of a text
- truncate cuts a text to a limit
- slugify turns a title into a slug
- title_case capitalises each word
"""

#: The checks the architect's node runs after a draft that these tests are not about, each finding nothing.
QUIET = {
    "app.graph.workflow._the_served_files_the_plan_leaves_out": lambda spec, state: [],
    "app.graph.workflow._settings_it_cannot_start_without": lambda spec: [],
}


def _architect(tmp_path, monkeypatch, *, switch="on", fit=None, fast=False):
    monkeypatch.setenv(SWITCH, switch)
    state = an_architect_state(tmp_path, document=SimpleNamespace(text=BRIEF), **({"fit": fit} if fit else {}))
    # In fast delivery the sections the core leaves empty are written by calls of their own.
    answer = a_specification(**({"data_flows": [], "test_cases": []} if fast else {}))
    return an_architect(state, answer, fast=fast, patches=QUIET)


def test_with_it_on_the_architect_of_a_small_brief_is_given_a_size(tmp_path, monkeypatch) -> None:
    update, asked, _ = _architect(tmp_path, monkeypatch)

    told = asked[0]
    assert "Specification sized to the brief: this brief states 4 acceptance criteria" in told
    assert "about 3,000 words" in told
    # What a builder or a test reads is never cut.
    assert "Never leave out an acceptance criterion, an interface contract line" in told
    assert update["stage"] == "architecture_review"


def test_in_fast_delivery_the_section_writers_are_given_it_too(tmp_path, monkeypatch) -> None:
    _, _, written = _architect(tmp_path, monkeypatch, fast=True)

    assert written and all("Specification sized to the brief" in part for part in written)


def test_the_size_follows_the_measured_criteria(tmp_path, monkeypatch) -> None:
    fit = {"verdict": "green", "measures": {"criteria": 18}}
    _, asked, _ = _architect(tmp_path, monkeypatch, fit=fit)

    assert "this brief states 18 acceptance criteria" in asked[0] and "about 7,200 words" in asked[0]


@pytest.mark.parametrize("switch, fit", [
    ("off", None),
    # A red brief keeps its whole detail: the medium brief needs it.
    ("on", {"verdict": "red", "measures": {"criteria": 17, "sprints": 4}}),
    # A brief whose size was not measured is not sized.
    ("on", {"verdict": "green", "measures": {"statements": 2}}),
])
def test_off_for_a_red_brief_or_an_unmeasured_one_nothing_is_said(tmp_path, monkeypatch, switch, fit) -> None:
    _, asked, _ = _architect(tmp_path, monkeypatch, switch=switch, fit=fit)

    assert "Specification sized to the brief" not in asked[0]


def test_the_design_review_is_told_the_size_the_architect_was_given(tmp_path, monkeypatch) -> None:
    from app.agents.architecture_reviewer import ArchitectureReviewOutput

    monkeypatch.setenv(SWITCH, "on")
    review = ArchitectureReviewOutput(status="approved", findings=[])
    _, asked = an_architecture_review(tmp_path, review, state={"document": SimpleNamespace(text=BRIEF)})

    assert "the architect was asked to keep this specification to about 3,000 words for a brief of 4" in asked[0]
    assert "do not ask for more prose" in asked[0]

    monkeypatch.setenv(SWITCH, "off")
    _, asked = an_architecture_review(tmp_path, review, state={"document": SimpleNamespace(text=BRIEF)})
    assert "Specification sized to the brief" not in asked[0]


def test_the_words_said_avoid_the_banned_words(monkeypatch) -> None:
    from app.agents import spec_sized

    monkeypatch.setenv(SWITCH, "on")
    state = {"document": SimpleNamespace(text=BRIEF)}
    for text in (spec_sized.rule_for(state), spec_sized.review_note(state)):
        assert text and not BANNED.search(text)
