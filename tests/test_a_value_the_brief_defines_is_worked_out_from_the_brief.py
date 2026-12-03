"""A value the brief defines is worked out from the brief, not from the specification's formula (LF.2027).

Measured on one command-line run, a silent loss: the brief defined a count in plain words and the specification wrote a
formula for it that gives one more than the brief's count on ordinary input, with worked examples to match. The first
design review saw the examples and the formula disagree and told the architect to bring the examples into line with
the formula - never asking which of them the brief gives. The suite's expected values were copied from those
examples, the product was built to them, the locked suite passed 33 of 33, and the hidden tests of that count failed.
The review was already given the brief, but its rule was about additions beyond the brief, not a value the brief
itself defines given otherwise.

What these tests prove: the design review and QA's author are told the rule, in words naming no case it was measured
on. That a model obeys it, only measured runs can show.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.acceptance import requests, suite
from app.agents import brief_over_spec
from app.agents.architecture_reviewer import build_architecture_review_request

BRIEF = "# Brief\n\n## Interface\n- `report` prints how many entries the file holds.\n"
BANNED = re.compile(r"\b(task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
#: The rule stays general: nothing of the measured case is named.
TOO_NEAR_THE_CASE = re.compile(r"\b(newlines?|trailing|line counts?|word counts?|characters?|wordstats|benchmark)\b", re.I)


def _plain(text: str) -> str:
    return " ".join(text.split())


@pytest.fixture(autouse=True)
def on(monkeypatch):
    monkeypatch.setenv("BRIEF_OVER_SPEC_ADDITIONS", "on")


@pytest.fixture()
def project(tmp_path: Path) -> Path:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "acceptance_criteria.md").write_text("- AC-1: It reports how many entries there are.\n")
    return tmp_path


def test_the_review_works_out_each_example_and_formula_from_the_brief_s_definition():
    said = _plain(build_architecture_review_request("The specification.", "/nowhere", BRIEF)["messages"][0]["content"])

    assert "each worked example" in said and "each formula" in said
    assert "from the brief's words alone" in said


def test_the_review_is_told_the_brief_not_the_formula_decides_which_side_is_wrong():
    said = _plain(build_architecture_review_request("The specification.", "/nowhere", BRIEF)["messages"][0]["content"])

    assert "the brief decides which is wrong, never the formula" in said


def test_qa_works_out_an_expected_value_from_the_brief_not_the_specification(project):
    said = _plain(requests.build_author_request(project, suite.criteria(project), brief=BRIEF)["messages"][0]["content"])

    assert "worked out from the brief's words for that test's own input" in said
    assert "never copied from an example or a formula of the specification" in said


def test_the_rules_name_nothing_they_were_measured_on():
    for said in (brief_over_spec.review_section("B"), brief_over_spec.qa_rule()):
        assert not BANNED.search(said)
    for said in (brief_over_spec.DEFINED_VALUE_REVIEW_RULE, brief_over_spec.DEFINED_VALUE_QA_RULE):
        assert not TOO_NEAR_THE_CASE.search(said)
