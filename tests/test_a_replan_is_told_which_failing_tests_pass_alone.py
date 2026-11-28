"""A re-planning lead is told which of the attempt's failing locked tests the harness ran alone and saw pass (LF.1701).

Measured on one run: a Go service's sprint was planned again after six locked tests expected id 1 and saw 6 or 14.
The suite dispute 18 minutes earlier had run each of the six alone against the product and seen all pass - the notes
of earlier spec files persisted in one database - and kept them locked. The lead was told only the assertions; it
spent 17 and more minutes and 67 reads (the three spec files, the suite's configuration and its service script 4-6
times each) working that out.
"""
from __future__ import annotations

import json
import re

from app.agents.technical_lead import build_milestone_planning_request

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
ALONE = ["[AC-7] note response has exactly id (number), title (string), body (string)",
         "[AC-8] POST /notes returns 201 with the created note",
         "[AC-13] PUT with empty title returns error and leaves note unchanged"]


def _attempt(*still_failing: str) -> dict:
    return {"number": 2, "reason": "exhausted remediation attempts", "defects": [
        {"status": "open", "owner": "backend", "found_in_round": 3,
         "description": f"{name.split()[0]} the acceptance suite says this does not work yet.",
         "actual_behavior": f"{name}: Error: expect(received).toBe(expected); Expected: 1; Received: 6"}
        for name in still_failing]}


def _request(root, attempt) -> str:
    return build_milestone_planning_request("1. Notes API.", "Notes API", str(root),
                                            last_attempt=attempt)["messages"][0]["content"]


def _disputed(root, passed_alone) -> None:
    (root / ".harness").mkdir()
    (root / ".harness" / "dispute-outcomes.jsonl").write_text(json.dumps(
        {"sprint": "0:2", "shown": passed_alone, "called_wrong": passed_alone, "passed_alone": passed_alone}) + "\n")


def test_the_replan_names_the_failing_tests_that_passed_alone(tmp_path):
    _disputed(tmp_path, ALONE)

    text = _request(tmp_path, _attempt(ALONE[0], ALONE[2]))

    measured = text[text.index("What the harness measured"):text.index("You are now planning")]
    assert "[AC-7] note response has exactly id" in measured and "[AC-13] PUT with empty title" in measured
    assert "[AC-8]" not in measured, "a test that no longer fails is not named"
    assert "on its own" in measured and "whole suite" in measured


def test_a_replan_with_nothing_measured_alone_is_as_before(tmp_path):
    assert "What the harness measured" not in _request(tmp_path, _attempt(ALONE[0]))


def test_what_the_lead_is_told_uses_none_of_the_banned_words(tmp_path):
    _disputed(tmp_path, ALONE)

    text = _request(tmp_path, _attempt(*ALONE))

    assert not BANNED.search(text[text.index("What the harness measured"):text.index("You are now planning")])
