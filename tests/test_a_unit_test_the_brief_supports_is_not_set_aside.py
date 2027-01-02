"""A unit test that disagrees with a green locked suite is judged against the brief before it is set aside or rewritten.

Measured on a finished program: the locked suite's own expected value dropped a character the brief keeps, the product
copied it, and the unit test that held the brief's rule was marked skipped at release, with no gap naming the loss.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

import pytest

from app import ci
from app.graph import defect_fix_modes, unit_tests_repaired
from app.graph import unit_test_against_the_brief as against_the_brief
from app.graph import unit_test_quarantine as quarantine
from app.stacks import unit_test_home
from app.tools import tests_only_writes

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
BRIEF = "A program that counts words. An apostrophe inside a word belongs to the word. Case is ignored."
SENTENCE = "An apostrophe inside a word belongs to the word."
KEY = f"tests/test_words.py{ci.WHERE}test_keeps_an_apostrophe"
OTHER = f"tests/test_words.py{ci.WHERE}test_wording_of_help"
OUTCOMES = {KEY: "failed", OTHER: "passed"}
SAID = {KEY: "AssertionError: expected [\"don't\"] but got ['don', 't']"}


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setenv("UNIT_TESTS_JUDGED_AGAINST_THE_BRIEF", "on")
    monkeypatch.setenv("UNIT_TEST_QUARANTINE", "on")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_words.py").write_text(
        "def test_keeps_an_apostrophe():\n    assert words(\"don't\") == [\"don't\"]\n\n\n"
        "def test_wording_of_help():\n    assert True\n")
    monkeypatch.setattr(unit_test_home, "is_a_unit_test_file", lambda root, name: True)
    return tmp_path


def _judged(root, reply, asked=None):
    def ask(system, text):
        if asked is not None:
            asked.append(f"{system}\n{text}")
        return reply

    with against_the_brief.judged_by(BRIEF, ask):
        return against_the_brief.supported(root, [KEY], SAID)


RIGHT = f'TEST 1: SUPPORTED "{SENTENCE}"'


def _set_aside_in_two_states(root):
    quarantine.after_a_green_measurement(root, OUTCOMES, "state-1", "", SAID)
    return quarantine.after_a_green_measurement(root, OUTCOMES, "state-2", "", SAID)


def test_a_test_the_brief_supports_is_raised_however_often_it_fails(root):
    _judged(root, RIGHT)

    assert _set_aside_in_two_states(root) == [KEY]
    assert quarantine.set_aside(root) == {}


@pytest.mark.parametrize("reply", [
    "TEST 1: AGAINST", "TEST 1: SILENT", "", "TEST 1: SUPPORTED",
    'TEST 1: SUPPORTED "Every apostrophe must always be kept by the program."',
], ids=["against", "silent", "no reply", "no quote", "a sentence the brief does not hold"])
def test_any_other_answer_leaves_the_test_to_the_rule_as_it_was(root, reply):
    assert _judged(root, reply) == {}

    assert _set_aside_in_two_states(root) == []


def test_at_release_it_is_judged_there_and_not_marked_skipped(root):
    before = (root / "tests" / "test_words.py").read_bytes()

    with against_the_brief.judged_by(BRIEF, lambda system, text: RIGHT):
        done = quarantine.set_aside_failing_at_release(root, OUTCOMES, SAID, lambda: True)

    assert done is None and (root / "tests" / "test_words.py").read_bytes() == before


def test_each_test_is_asked_about_once_for_its_code_as_it_stands(root):
    asked = []
    _judged(root, RIGHT, asked)
    _judged(root, RIGHT, asked)
    assert len(asked) == 1

    path = root / "tests" / "test_words.py"
    path.write_text(path.read_text().replace("words(", "count("))
    _judged(root, "TEST 1: AGAINST", asked)
    assert len(asked) == 2 and against_the_brief.supported(root, [KEY]) == {}


def test_off_nobody_is_asked(root, monkeypatch):
    monkeypatch.setenv("UNIT_TESTS_JUDGED_AGAINST_THE_BRIEF", "off")
    asked = []

    assert _judged(root, RIGHT, asked) == {} and asked == []


def test_it_is_not_rewritten_to_agree_with_the_product(root, monkeypatch):
    _judged(root, RIGHT)
    monkeypatch.setattr(unit_tests_repaired, "_the_report", lambda base: (OUTCOMES, SAID))
    monkeypatch.setattr("app.graph.rewritten_fixes.fix_by_rewriting", lambda *a, **k: pytest.fail("rewritten"))

    assert unit_tests_repaired.repaired(root, model=object(), measure=lambda: (False, ""), output="") is None


def test_its_fixer_may_change_the_product_at_once_and_is_told_the_brief_s_sentence(root, monkeypatch):
    _judged(root, RIGHT)
    monkeypatch.setenv("TESTS_ONLY_WRITES", "on")
    monkeypatch.setattr("app.graph.settle_when_green._a_unit_test_failure", lambda *a: True)
    monkeypatch.setattr(defect_fix_modes, "_the_suite_is_green", lambda *a: True)
    defect = SimpleNamespace(description=f"The unit tests fail: {KEY}", actual_behavior="", status="open", source="")
    cycle = SimpleNamespace(defects=[defect], attempts=[])
    monkeypatch.setattr("app.sprint.failed_fix_tries", lambda *a: 0)
    state = {"repository": SimpleNamespace(root_path=str(root)), "test_round": 1, "remediation": cycle}
    config = {"configurable": {}}

    defect_fix_modes.begin(state, config, cycle, 0, "defect_fix_1_0")
    said = defect_fix_modes.briefing(state, config, 0)
    held = tests_only_writes.holds(defect_fix_modes._run_id(config), "defect_fix_1_0")
    defect_fix_modes.end(config, "defect_fix_1_0")

    assert not held and SENTENCE in said and "leave the unit test as it is" in said
    assert not BANNED.search(said)


def test_the_judge_is_shown_the_brief_the_test_and_its_failure_and_asked_for_the_sentence(root):
    asked = []
    _judged(root, RIGHT, asked)

    (text,) = asked
    assert BRIEF in text and 'words("don\'t")' in text and "but got" in text and "word for word" in text
    assert not BANNED.search(text)


def test_a_round_judges_the_tests_failing_in_its_report(root, monkeypatch):
    class Model:
        def invoke(self, messages, **kwargs):
            assert BRIEF in messages[-1].content
            return SimpleNamespace(content=RIGHT)

    monkeypatch.setattr(unit_tests_repaired, "_the_report", lambda base: (OUTCOMES, SAID))
    against_the_brief.judge_this_round(
        {"repository": SimpleNamespace(root_path=str(root)), "document": SimpleNamespace(text=BRIEF)}, Model)

    assert against_the_brief.supported(root, [KEY]) == {KEY: SENTENCE}
