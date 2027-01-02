"""Examples in a brief are not the whole rule, names are ordered as a person reads them, and a limit the specification
adds gives no answer the brief does not (M2.46, M2.44, M2.31).

These are sentences told to models: what is checked is that each stage that fills such a gap is given its own.
"""
from __future__ import annotations

import re

import pytest

from app.acceptance.requests import build_author_request
from app.agents import principal_architect, product_manager
from app.agents.brief_over_spec import review_section

BANNED = re.compile(r"\b(?:tasks?|to-do|todo|button|click|checkbox)\b", re.I)


def _flat(text: str) -> str:
    return " ".join(str(text).split())


def _the_writer_of_the_suite(tmp_path) -> str:
    return build_author_request(tmp_path, [])["messages"][0]["content"]


def _sentence_with(text: str, *words: str) -> str:
    """The sentence holding every one of `words`; "" when the stage is told none."""
    return next((s for s in re.split(r"(?<=[.:;]) ", _flat(text)) if all(w in s for w in words)), "")


@pytest.mark.parametrize("prompt", [product_manager._SYSTEM_PROMPT, principal_architect._SYSTEM_PROMPT],
                         ids=["intake", "specification"])
def test_who_fills_a_gap_is_told_examples_open_a_list(prompt):
    opens = _sentence_with(prompt, '"such as"', '"for example"', "never close it")
    cannot_exist = _sentence_with(prompt, "cannot exist", "in an option")

    assert opens and cannot_exist
    assert not BANNED.search(opens + cannot_exist)


def test_the_specification_is_told_how_a_person_reads_names_in_order():
    said = _sentence_with(principal_architect._SYSTEM_PROMPT, "names in order", "capitals do not count")

    assert said and not BANNED.search(said)


def test_the_specification_and_its_review_are_told_to_look_past_an_added_limit(monkeypatch):
    monkeypatch.setenv("BRIEF_OVER_SPEC_ADDITIONS", "on")

    for prompt in (principal_architect._SYSTEM_PROMPT, review_section("# A brief\n")):
        said = _sentence_with(prompt, "limit, rounding step", "the brief's words give")
        assert said and not BANNED.search(said)


def test_the_suite_s_writer_is_asked_for_a_test_of_each(tmp_path):
    request = _the_writer_of_the_suite(tmp_path)
    asked = [_sentence_with(request, "one test holds a case", "does not name"),
             _sentence_with(request, "one test holds a value just past it"),
             _sentence_with(request, "one test uses names that differ in capitals")]

    assert all(asked)
    assert not BANNED.search(" ".join(asked))
