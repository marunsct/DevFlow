"""A sprint whose acceptance suite is fully green goes to the escalation when only unit tests are open, not to another re-plan.

Measured on a small-model run: 18 of 18 acceptance criteria passed from the eighteenth minute; the one open defect was a
unit test the model had written; the sprint was planned, drafted and measured again, three passes ending the same way.
Behind `SETTLE_WHEN_ACCEPTANCE_IS_GREEN`.
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from app.acceptance import suite
from app.graph import settle_when_green

UNIT = SimpleNamespace(status="open", description="The unit tests fail. It says: loadNotes throws on malformed JSON")
CRITERION = SimpleNamespace(status="open", description="[AC-5] Delete a note - the acceptance suite says this does not work yet.")


def _result(root, **fields):
    path = root / suite.RESULT_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"ran": True, "passed": 19, "failed": 0, **fields}))


@pytest.fixture(autouse=True)
def _on(monkeypatch):
    monkeypatch.setenv("SETTLE_WHEN_ACCEPTANCE_IS_GREEN", "on")


WORDED_BY_THE_ROUND = SimpleNamespace(
    status="open", caught_by="npm test", failing_criteria=[],
    description="The error handler answers with 'Internal Server Error' where the test expects an empty body",
)


@pytest.mark.parametrize("defects, replans", [([UNIT], 1), ([UNIT], 0), ([WORDED_BY_THE_ROUND, UNIT], 1)],
                         ids=["after one replan", "at the first exhaustion", "a unit defect the round worded"])
def test_a_green_suite_with_only_unit_test_defects_open_settles(tmp_path, defects, replans):
    """Owner 2026-10-27: measured on one run, the one re-plan the rule waited for redrafted a product whose 12
    acceptance tests all passed, for the model's own unit test, and the escalation then accepted it as it was."""
    _result(tmp_path)
    assert settle_when_green.applies(tmp_path, defects, replans=replans) is True


@pytest.mark.parametrize("fields", [{"failed": 1}, {"passed": 0}, {"ran": False}, {"problem": "The product did not start"}])
def test_a_suite_that_is_not_green_does_not_settle(tmp_path, fields):
    _result(tmp_path, **fields)
    assert settle_when_green.applies(tmp_path, [UNIT], replans=1) is False


@pytest.mark.parametrize("defects", [
    [UNIT, CRITERION], [],
    [SimpleNamespace(status="open", caught_by="", failing_criteria=[], description="The code could be cleaner")],
    [SimpleNamespace(status="open", caught_by="npm test", failing_criteria=["AC-5"], description="Delete is wrong")],
], ids=["an open criterion", "nothing open", "an opinion with no failing command", "a defect naming a criterion"])
def test_other_open_defects_do_not_settle(tmp_path, defects):
    _result(tmp_path)
    assert settle_when_green.applies(tmp_path, defects, replans=1) is False


def test_off_nothing_changes(tmp_path, monkeypatch):
    monkeypatch.setenv("SETTLE_WHEN_ACCEPTANCE_IS_GREEN", "off")
    _result(tmp_path)
    assert settle_when_green.applies(tmp_path, [UNIT], replans=1) is False


def test_the_replan_asks_before_it_plans_again(tmp_path, monkeypatch):
    """A settled sprint goes to the escalation on its first re-plan, not after the revision limit."""
    from workflow_node_stubs import end_an_attempt  # the one decision since LR.26

    update, asked = end_an_attempt(monkeypatch, tmp_path, "SETTLE", sprint_replan_count=0)

    assert asked[0]["root"] == str(tmp_path) and asked[0]["replans"] == 0
    assert update["stage"] == "escalation" and "the decision's reason" in str(update)
