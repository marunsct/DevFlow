"""A locked test's own fault reaches the dispute however many tests fail beside it (LF.2142).

Measured on a copy of a failed medium run: 37 locked tests failed. A dispute shows the QA lead six of them, and they
were the first six in the criteria's order - six tests answered 429 at one line of the suite's sign-in helper, which
the harness sends to QA by itself. The suite's own faults behind the rest (two sign-in helpers giving one user, a
cookie attribute compared case by case, 404 expected where the product rightly answers 401 first) were never shown,
so no dispute could rule on them, and the fixers never reached the product's real fault behind them.

The judge here is a stand-in that can rule only on the tests its request shows it.
"""
from __future__ import annotations

import json
import re

import pytest

from app.acceptance import suite
from app.agents.suite_dispute import DisputeRuling, SuiteDisputeWithRulings
from app.graph import acceptance_nodes

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


def _at_a_helper(expected: int, received: int, helper: str, line: int, test_line: int) -> str:
    return (f"Error: expect(received).toBe(expected) // Object.is equality\n\n    Expected: {expected}\n"
            f"    Received: {received}\n\n    at {helper} (/workspace/app/acceptance/helpers.js:{line}:29)\n"
            f"    at /workspace/app/acceptance/records.spec.js:{test_line}:5\n")


#: Criterion -> (its text, word for word, and its failing tests as (name, failure)).
CRITERIA = {
    # Many tests refused for calling too often at one helper: the harness names these by itself.
    "AC-1": ("A person signs up with an email and a password and then signs in again later",
             [(f"[AC-1] signs in case {n}", _at_a_helper(200, 429, "signIn", 12, 100 + n)) for n in range(6)]),
    "AC-2": ("A person keeps a list of records that only that person can open and change",
             [(f"[AC-2] keeps record {n}", _at_a_helper(200, 429, "signIn", 12, 200 + n)) for n in range(6)]),
    # Many tests the product fails at one helper: one cause, the product's.
    "AC-3": ("A record is made with a title and a note and is read back as it was given",
             [(f"[AC-3] makes record {n}", _at_a_helper(201, 500, "makeRecord", 40, 300 + n)) for n in range(5)]),
    "AC-4": ("A record changed by its owner is read back with every change kept in place",
             [(f"[AC-4] changes record {n}", _at_a_helper(200, 500, "makeRecord", 40, 400 + n)) for n in range(5)]),
    # The suite's own faults, one test each, after all of them.
    "AC-6": ("A record made by one person is never shown to any other signed in person",
             [("[AC-6] another person cannot open the first person's record",
               "Error: expect(received).toBe(expected)\n\n    Expected: 404\n    Received: 200\n\n"
               "    at /workspace/app/acceptance/sharing.spec.js:756:27\n")]),
    "AC-7": ("Signing in sets a refresh cookie that is http only and same site strict",
             [("[AC-7] signing in sets a strict same-site cookie",
               "Error: expect(received).toContain(expected)\n\n    Expected substring: \"SameSite=Strict\"\n"
               "    Received string:    \"refresh=abc; HttpOnly; Path=/; SameSite=strict\"\n\n"
               "    at /workspace/app/acceptance/auth.spec.js:104:32\n")]),
    "AC-8": ("A request for a record that does not exist is answered with not found",
             [("[AC-8] reading a missing record answers 404",
               "Error: expect(received).toBe(expected)\n\n    Expected: 404\n    Received: 401\n\n"
               "    at /workspace/app/acceptance/errors.spec.js:86:24\n")]),
}
#: The tests no right product can pass, and what each asserts.
FAULTS = {
    "[AC-6] another person cannot open the first person's record":
        "its two sign-in helpers give one and the same person, so the second person is the first",
    "[AC-7] signing in sets a strict same-site cookie":
        "the cookie's same-site attribute is compared letter case by letter case, though its case does not matter",
    "[AC-8] reading a missing record answers 404":
        "a request with no sign-in is answered not found, though the product refuses it as unauthorised first",
}


def _measured(root) -> None:
    path = root / suite.RESULT_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"ran": True, "criteria": {
        cid: {"id": cid, "text": text, "status": "failed",
              "tests": [{"name": name, "outcome": "failed", "message": message} for name, message in tests]}
        for cid, (text, tests) in CRITERIA.items()}}))


def _criterion_of(name: str) -> str:
    return next(text for text, tests in CRITERIA.values() if any(name == test for test, _ in tests))


def _dispute(monkeypatch, tmp_path):
    """The dispute node run for real on the measurement; the judge rules only on the tests its request shows."""
    from workflow_node_stubs import run_node

    _measured(tmp_path)
    seen = {"request": "", "to_repair": []}

    def judge(state, config, *, stage_name, initial_request, output_key, **kwargs):
        text = "\n".join(str(m.get("content")) for m in initial_request["messages"])
        seen["request"] = text
        shown = re.findall(r"^### (.+)$", text, re.M)
        return {output_key: SuiteDisputeWithRulings(
            cannot_pass=[f"{name} - {FAULTS[name]}" for name in shown if name in FAULTS], rulings=[
            DisputeRuling(test=name, the_test_is_wrong=name in FAULTS,
                          the_test_asserts=FAULTS.get(name, "the product answers as its criterion says"),
                          the_standard_says=_criterion_of(name))
            for name in shown]), "stage": kwargs.get("next_stage")}

    def reopen(state, to_repair, **kwargs):
        seen["to_repair"] = list(to_repair)
        return {"stage": "acceptance_author"}

    monkeypatch.setattr(suite, "is_locked", lambda root: True)
    monkeypatch.setattr(acceptance_nodes, "criteria_due", lambda state: list(CRITERIA))
    run_node(monkeypatch, tmp_path, "acceptance_dispute", overrides={
        "app.graph.workflow._run_gated_agent": judge,
        "app.acceptance.suite.suite_files": lambda root: [],
        # Running a test alone starts the product in the sandbox: every named test fails alone too.
        "app.graph.acceptance_nodes.tests_that_fail_alone": lambda root, named: (list(named), []),
        "app.graph.acceptance_nodes.tests_whose_service_stayed_up": lambda root, named: (list(named), []),
        # The run's reclassification room is not what is measured here.
        "app.graph.acceptance_nodes.within_the_cap_by_cause": lambda state, groups: (
            [line for group in groups for line in group], [], len(groups)),
        "app.graph.acceptance_nodes.reopen_the_suite_for": reopen,
    }, current_sprint_index=2, sprint_attempts=[{"sprint_index": 2, "status": "Failed"}])
    return seen


def test_each_fault_of_the_suite_is_shown_to_the_judge_and_sent_to_repair_among_many_failures(monkeypatch, tmp_path):
    seen = _dispute(monkeypatch, tmp_path)

    sent = {line.split("`")[1] for line in seen["to_repair"]}
    assert set(FAULTS) <= sent
    # The refused tests still go to the repair by the harness's own reading, though no longer shown first.
    assert {f"[AC-1] signs in case {n}" for n in range(6)} <= sent
    # The product's own failures stay the product's.
    assert not any(name.startswith(("[AC-3]", "[AC-4]")) for name in sent)


def test_the_judge_is_shown_one_test_of_a_cause_many_tests_share_and_told_how_many_were_left_out(monkeypatch, tmp_path):
    seen = _dispute(monkeypatch, tmp_path)

    shown = re.findall(r"^### (.+)$", seen["request"], re.M)
    assert len(shown) == 6
    assert sum(name.startswith(("[AC-3]", "[AC-4]")) for name in shown) <= 3
    assert "6 of 25 failing tests are shown" in seen["request"]
    assert not BANNED.search(seen["request"].split("--- The locked tests")[1].split("###")[0])


@pytest.mark.parametrize("on,most", [("off", 6), ("on", 12)])
def test_with_every_cause_seen_the_window_widens_to_one_test_for_each_way_they_fail(monkeypatch, on, most):
    from app.agents.suite_dispute import the_failures_to_show

    monkeypatch.setenv("DISPUTE_SEES_EVERY_CAUSE", on)
    failing = [(f"[AC-{n}] fails its own way", f"AC-{n}: criterion {n}", f"Expected: 1\nReceived: {n}")
               for n in range(1, 15)]

    shown = the_failures_to_show(failing)

    assert [name for name, _, _ in shown] == [f"[AC-{n}] fails its own way" for n in range(1, most + 1)]


def test_a_few_failures_are_all_shown_as_they_were():
    from app.agents.suite_dispute import the_failures_to_show

    failing = [(f"[AC-{n}] fails", f"AC-{n}: c", "Expected: 1\nReceived: 2") for n in (3, 1, 2)]

    assert the_failures_to_show(failing) == failing
