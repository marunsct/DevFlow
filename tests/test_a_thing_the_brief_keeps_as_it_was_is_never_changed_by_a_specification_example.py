"""A thing the brief says is kept exactly as it was is never changed by the specification's example or step (LF.2257).

Measured on one run: the brief said a function leaves its input's spacing "exactly as it was"; the specification's worked
example and algorithm changed one kind of spacing character into another, the design review let it stand, the tests
copied the example, and the product shipped with the brief's sentence broken and a green suite.

What these tests prove: with the switch on, the design review is told that an example or step changing a thing the brief
keeps as it was is a major finding, and the brief decides over the example; with it off, nothing is added; the words stay
general and use none of the banned ones. What they do not prove: that a model obeys the rule.
"""
from __future__ import annotations

import re

from app.agents import brief_over_spec
from app.agents.architecture_reviewer import build_architecture_review_request

BRIEF = "# Brief\n\n- `shout(text)` upper-cases the text and leaves everything else exactly as it was.\n"
BANNED = re.compile(r"\b(task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
TOO_NEAR_THE_CASE = re.compile(r"\b(whitespace|tab|line feed|newline|title|textkit|benchmark)\b", re.I)


def _review() -> str:
    return build_architecture_review_request("The specification.", "/nowhere", BRIEF)["messages"][0]["content"]


def test_the_review_is_told_an_example_that_changes_a_kept_thing_contradicts_the_brief(monkeypatch):
    monkeypatch.setenv("BRIEF_OVER_SPEC_ADDITIONS", "on")
    said = " ".join(_review().split())

    assert "kept, copied or left exactly as it was" in said
    assert "the example is the one to change" in said


def test_with_the_switch_off_the_rule_is_not_added(monkeypatch):
    monkeypatch.setenv("BRIEF_OVER_SPEC_ADDITIONS", "off")

    assert "left exactly as it was" not in " ".join(_review().split()).replace("everything else exactly", "")


def test_the_rule_is_general_and_uses_no_banned_word():
    rule = brief_over_spec.KEPT_AS_IT_WAS_REVIEW_RULE

    assert not BANNED.search(rule)
    assert not TOO_NEAR_THE_CASE.search(rule)


def test_a_held_release_is_told_the_brief_decides_over_a_test_that_asserts_what_it_rules_out():
    """The hold kept "every acceptance test passing" even where a locked test copied the specification's example."""
    from app.graph import open_findings_at_release

    said = " ".join(open_findings_at_release.HELD_SAID.split())

    assert "the brief decides" in said
    assert not BANNED.search(said)
