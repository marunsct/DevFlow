"""A sprint planned again while its locked suite passes is told to change the unit tests and the named gap only (LF.1901).

Measured on two runs: every acceptance criterion passed and only the project's own unit tests failed or were thin; the
sprint was planned again and the work orders asked for rewrites of the working product ("handle all exceptions" in
the service). One product stopped starting, the other fell from 18 of 18 criteria to 3.
"""
from __future__ import annotations

import re

from app.acceptance import suite
from app.agents.technical_lead import GREEN_SUITE_MARK, build_milestone_planning_request

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
ATTEMPT = {"number": 1, "reason": "exhausted remediation attempts", "defects": [
    {"status": "open", "owner": "backend", "found_in_round": 2,
     "description": "The unit tests fail. tests/ServiceTest: expected 404, got 500"}]}


def _request(root, attempt) -> str:
    return build_milestone_planning_request("1. Notes API.", "Notes API", str(root),
                                            last_attempt=attempt)["messages"][0]["content"]


def _measured(monkeypatch, **result) -> None:
    monkeypatch.setattr(suite, "last_result", lambda root: {"ran": True, "problem": "", **result})


def _section(text: str) -> str:
    return text[text.index(GREEN_SUITE_MARK):text.index("You are now planning")]


def test_a_replan_on_a_green_suite_may_change_unit_tests_and_the_named_gap_only(tmp_path, monkeypatch):
    _measured(monkeypatch, passed=18, failed=0)

    section = _section(_request(tmp_path, ATTEMPT))

    assert "add unit tests" in section and "the one change a defect above names" in section
    assert "No work order rewrites, restructures or reformats a product file the suite proves" in section
    assert "puts its best version back at once" in section


def test_a_replan_with_failing_acceptance_tests_or_a_first_plan_is_not_bounded(tmp_path, monkeypatch):
    _measured(monkeypatch, passed=12, failed=6)
    assert GREEN_SUITE_MARK not in _request(tmp_path, ATTEMPT)

    _measured(monkeypatch, passed=18, failed=0)
    assert GREEN_SUITE_MARK not in _request(tmp_path, None)

    _measured(monkeypatch, passed=18, failed=0, problem=f"{suite.PRODUCT_DID_NOT_START}: own start failed")
    assert GREEN_SUITE_MARK not in _request(tmp_path, ATTEMPT)


def test_what_the_lead_is_told_uses_none_of_the_banned_words(tmp_path, monkeypatch):
    _measured(monkeypatch, passed=18, failed=0)

    assert not BANNED.search(_section(_request(tmp_path, ATTEMPT)))
