"""A defect two fixes have failed is sent a third fixer only with something new in hand (deep review 2026-11-29 item 2,
LF.1661, `THIRD_ATTEMPT_NEEDS_SOMETHING_NEW`).

Measured before it, over 13 runs: attempts at one defect fixed 23 of 63 at the first, 5 of 19 at the second and 0 of
11 at the third or later, and a failed visit ran to its call budget, about 4.8 model minutes. A third fixer shown what
the second was shown wrote what the second wrote.
"""

from __future__ import annotations

import json
import re

import pytest

from app.graph import cause_journal, third_attempt
from app.observability.transcript import read_transcript

DESCRIPTION = "POST /notes accepts a title of only spaces"
SEEN = "Expected status 422, received 201 (took 12ms at 10:41:07)"
BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


@pytest.fixture(autouse=True)
def _on(monkeypatch):
    monkeypatch.setenv("THIRD_ATTEMPT_NEEDS_SOMETHING_NEW", "on")


def _visit(tmp_path, failed: int, actual: str = SEEN, description: str = DESCRIPTION, patches=None, **fields):
    """The fix round's visit to one open defect that `failed` fixes have failed, its tests now printing `actual`."""
    from workflow_nodes import a_defect, a_fix_stage

    defect = a_defect(description, fix_attempts=failed, actual_behavior=actual, **fields)
    return a_fix_stage(tmp_path, [defect], patches={"app.graph.workflow._fast_delivery": lambda: False,
                                                    **(patches or {})})


def test_a_third_fixer_shown_the_same_failure_is_not_sent(tmp_path):
    _visit(tmp_path, failed=1)

    _, asked = _visit(tmp_path, failed=2, actual=SEEN.replace("12ms at 10:41:07", "15ms at 10:52:30"))

    assert asked["gated"] == []


def test_a_third_fixer_is_sent_when_the_failure_changed(tmp_path):
    _visit(tmp_path, failed=1)

    _, asked = _visit(tmp_path, failed=2, actual="Expected status 422, received 500: TypeError: title.trim is not a function")

    assert len(asked["gated"]) == 1


def test_a_third_fixer_is_sent_with_a_diagnosis_made_since_the_last_failed_fix(tmp_path):
    from workflow_nodes import a_defect

    _visit(tmp_path, failed=1)
    cause_journal.add_hypothesis(tmp_path, a_defect(DESCRIPTION),
                                 "The handler checks for an empty title before trimming it.")

    _, asked = _visit(tmp_path, failed=2)

    assert len(asked["gated"]) == 1


def test_a_defect_held_says_why_and_its_record_is_the_switch_s_signal(tmp_path, monkeypatch):
    from app.observability.switch_firing import SIGNALS

    _visit(tmp_path, failed=1)
    _visit(tmp_path, failed=2, patches={"app.observability.transcript._run_id_from_config": lambda: "run-held"})

    held = [r for r in read_transcript("run-held") if r.get("kind") == "third_attempt"]
    left = [r for r in read_transcript("run-held") if r.get("kind") == "defect" and r.get("event") == "left open"]
    assert len(held) == 1 and SIGNALS["THIRD_ATTEMPT_NEEDS_SOMETHING_NEW"] in json.dumps(held)
    assert left and "nothing is new" in left[0]["detail"]


def test_a_criterion_s_defect_held_goes_to_the_qa_lead_s_dispute(tmp_path):
    criterion = "[AC-13] POST /notes rejects a title of only spaces - the acceptance suite says this does not work yet."
    _visit(tmp_path, failed=1, description=criterion)

    update, asked = _visit(tmp_path, failed=2, description=criterion,
                           patches={"app.graph.workflow._a_dispute_may_be_held_now": lambda state, also=None: True})

    assert asked["gated"] == [] and update["stage"] == "acceptance_dispute"
    assert "AC-13" in update["dispute_reason"]


def test_a_defect_that_stops_the_product_starting_is_always_sent(tmp_path):
    start = "The product does not start: the server exits before it listens"
    _visit(tmp_path, failed=1, description=start, kind="start_failure")

    _, asked = _visit(tmp_path, failed=2, description=start, kind="start_failure")

    assert len(asked["gated"]) == 1


def test_switched_off_the_third_fixer_is_sent_as_before(tmp_path, monkeypatch):
    _visit(tmp_path, failed=1)
    monkeypatch.setenv("THIRD_ATTEMPT_NEEDS_SOMETHING_NEW", "off")

    _, asked = _visit(tmp_path, failed=2)

    assert len(asked["gated"]) == 1


def test_fixed_side_by_side_a_defect_held_is_passed_over_and_no_fixer_is_sent_to_it(tmp_path):
    from workflow_nodes import a_defect, a_fix_stage

    _visit(tmp_path, failed=1)
    held = a_defect(DESCRIPTION, fix_attempts=2, actual_behavior=SEEN)
    fresh = a_defect("GET /notes/9 answers 500 for an unknown id", affected_files=["app/store.js"])

    update, asked = a_fix_stage(tmp_path, [held, fresh], patches={
        "app.graph.workflow._fixes_run_side_by_side": lambda: True, "app.graph.workflow._fast_delivery": lambda: False})

    assert asked["gated"] == [] and "fix_batch" not in update
    assert update["fixes_tried"] == ["defect_fix_2_0"]


def test_the_words_the_harness_writes_avoid_the_product_words():
    assert not BANNED.search(third_attempt.SAID)
