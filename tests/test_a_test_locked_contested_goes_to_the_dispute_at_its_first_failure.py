"""A locked test the reading against the brief says asserts a result the brief never gives goes to the dispute at its
first failure, before any fixer is sent (LF.2430).

Measured on a library splitting text into slugs: the reading against the brief said the locked test asserts
`slugify("ABC 123") == "abc123"`, a result the brief's rule (each run of any other characters becomes a single hyphen)
never gives; the suite was locked with that line open once no round was left, and a fixer was sent to bend the product
to the test. A test locked so is contested: its failure goes to the judge of the brief first.
"""
from __future__ import annotations

import json
import re
from types import SimpleNamespace

import the_fix_stage
from the_fix_stage import a_defect, a_state

import test_a_brief_rule_the_suite_does_not_hold_goes_back_before_the_lock as before_the_lock
from app.acceptance import suite
from app.agents.specialists import SpecialistOutput
from app.graph import locked_test_judged_first

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
TEST = "test_ac1_ac6_slugify_documented_example_and_edge_cases"
MEASURED = f"acceptance.test_slug.{TEST}"


def _locked_with_the_line_open(tmp_path, monkeypatch, verdict=before_the_lock.SLUG_VERDICT):
    """The suite locked at its last round with what the reading against the brief said still open."""
    update = before_the_lock._reviewed(tmp_path, monkeypatch, before_the_lock.Model(verdict), rounds=5)
    assert suite.is_locked(tmp_path)
    return update


def _its_test_fails(root):
    (root / suite.RESULT_FILE).write_text(json.dumps({
        "ran": True, "passed": 0, "failed": 1,
        "criteria": {"AC-1": {"status": "failing", "text": "criterion AC-1",
                              "tests": [{"name": MEASURED, "outcome": "failed",
                                         "message": "AssertionError: assert 'abc-123' == 'abc123'"}]}}}))


def _the_first_fix(root, update, monkeypatch):
    monkeypatch.setattr("app.stacks.scaffold.sandbox_runner",
                        lambda root: lambda argv, category, project: {"returncode": 1, "stdout": ""})
    defect = a_defect(f"[AC-1] {TEST} fails: the digits are joined to the letters by a hyphen", fix_attempts=0)
    state = a_state(root, defect, document=SimpleNamespace(text=before_the_lock.SLUG_BRIEF),
                    acceptance_open_problems=update.get("acceptance_open_problems") or [])
    return the_fix_stage.run(root, state, candidate_model=SimpleNamespace(name="candidates"),
                             candidate=SpecialistOutput(changed_files=["notes/slug.py"], tests=[TEST]))


def test_a_test_locked_contested_goes_to_the_judge_of_the_brief_before_the_first_fixer(tmp_path, monkeypatch):
    update = _locked_with_the_line_open(tmp_path, monkeypatch)
    _its_test_fails(tmp_path)

    sent, seen = _the_first_fix(tmp_path, update, monkeypatch)

    assert sent.get("stage") == "acceptance_dispute", "no product fixer is sent for a test locked contested"
    assert "agent" not in seen.events and seen.candidates == []
    reason = sent["dispute_reason"]
    assert TEST in reason and "a result the brief never gives" in reason
    assert not BANNED.search(reason)


def test_a_test_the_reading_left_alone_goes_to_its_first_fixer_as_before(tmp_path, monkeypatch):
    update = _locked_with_the_line_open(tmp_path, monkeypatch, {"contradictions": [], "unpinned": []})
    _its_test_fails(tmp_path)

    sent, seen = _the_first_fix(tmp_path, update, monkeypatch)

    assert sent.get("stage") != "acceptance_dispute"
    assert locked_test_judged_first.contested_at_the_lock(tmp_path, MEASURED) == ""


def test_a_later_lock_with_no_such_line_open_lifts_the_contest(tmp_path, monkeypatch):
    _locked_with_the_line_open(tmp_path, monkeypatch)
    assert locked_test_judged_first.contested_at_the_lock(tmp_path, MEASURED)

    locked_test_judged_first.contest_at_the_lock(tmp_path, [], suite.test_bodies(tmp_path))

    assert locked_test_judged_first.contested_at_the_lock(tmp_path, MEASURED) == ""


NO_CRITERION = ["`[AC-10] a refused title stays typed in` names AC-10, which is not a criterion of this product."]


def test_a_test_of_no_criterion_of_the_product_is_locked_contested_and_others_are_not(tmp_path):
    names = ["[AC-10] a refused title stays typed in", "[AC-1] [AC-10] an added title is listed",
             "[AC-1] the list is kept after a reload", "the page opens without an error"]

    locked_test_judged_first.contest_at_the_lock(tmp_path, NO_CRITERION, names)

    contested = [name for name in names if locked_test_judged_first.contested_at_the_lock(tmp_path, name)]
    assert contested == names[:1]


def test_a_test_of_no_criterion_goes_to_the_judge_before_the_first_fixer(tmp_path, monkeypatch):
    update = _locked_with_the_line_open(tmp_path, monkeypatch, {"contradictions": [], "unpinned": []})
    locked_test_judged_first.contest_at_the_lock(
        tmp_path, [f"`{TEST}` names AC-1, which is not a criterion of this product.",
                   f"`{TEST}` names AC-6, which is not a criterion of this product."], suite.test_bodies(tmp_path))
    _its_test_fails(tmp_path)

    sent, seen = _the_first_fix(tmp_path, update, monkeypatch)

    assert sent.get("stage") == "acceptance_dispute" and "agent" not in seen.events
    assert "no criterion of this product" in sent["dispute_reason"]
    assert not BANNED.search(sent["dispute_reason"])
