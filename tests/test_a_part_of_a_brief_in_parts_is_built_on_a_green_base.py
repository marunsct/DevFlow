"""A part of a brief built in parts defers no criterion the interface it hands on names, and a part released with one
deferred because it failed is held (combined plan 2026-12-22, item 8; LF.2448; behind `MEDIUM_BRIEF_AS_CHAINED_PARTS`).

Measured on the medium runs: sprints 1 and 2 were accepted with 3 and 4 criteria deferred, sign-up itself among them,
and nothing later was built on a green base. A chain makes it worse: the next part is a new run seeded from this one,
so a deferred criterion its interface names is a hole under every part after it. With the switch on, a stuck sprint of
a part failing such a criterion is planned again once and then stopped, the last sprint included; and a part released
with one deferred because it failed is recorded as a partial delivery, so no next part starts on it.

LF.2448: any deferral at all held the part and stopped the sprint, so a criterion QA judged no automated test can
check (a container file, migrations being required) ended every chain at its first part, and every medium sprint of
the week ended by deferring. Now only the interface-bound criteria are held; every other deferral is made under the
ordinary rules and kept as a stated cut of the part, listed on the handover page. A whole run, and every run with the
switch off, defers as before.
"""
from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from app.acceptance import junit, suite
from app.acceptance.criteria import number
from app.agents.scrum_master import SprintDefinition, SprintPlanOutput
from app.graph import chained_parts, escalation, run_fit
from chained_briefs import BRIEF as CHAINED_BRIEF, answering, reply

BANNED = re.compile(r"\b(task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
BRIEF = ("# Brief\n## Features\n- Sign up at `POST /signup`\n- Sign in at `POST /signin`\n- Add a note\n- List notes\n"
         "- Delete a note\n- Search notes\n")
CONFIG = {"configurable": {"thread_id": "t"}}
STUCK = "Sprint 'Accounts' was re-planned 3 times and still could not be accepted"
NOT_FOUND = "assert 404 == 201"
#: Sprint 1 passes most of its tests; later tests fail only on work not built yet: a deferral nothing later needs.
MOSTLY_GREEN = {
    "AC-1": ["", ""], "AC-2": ["", "assert 400 == 422"],
    "AC-3": [NOT_FOUND, NOT_FOUND], "AC-4": [NOT_FOUND], "AC-5": [NOT_FOUND], "AC-6": [NOT_FOUND],
}
#: The part's last sprint: everything passes but one test of its last criterion.
LAST_STUCK = {"AC-1": [""], "AC-2": [""], "AC-3": [""], "AC-4": [""], "AC-5": [""], "AC-6": ["", "assert 400 == 422"]}
A_PART = {"parts": [{"title": "Accounts and notes", "run_id": "run-a", "freezes": "POST /signup and POST /signin"},
                    {"title": "Search", "run_id": ""}], "this_part": 0}
A_CUT_REFUSED = {"parts": [], "why_not": "the reply named no parts"}


@pytest.fixture
def switched_on(monkeypatch):
    monkeypatch.setenv("MEDIUM_BRIEF_AS_CHAINED_PARTS", "on")


def _plan() -> SprintPlanOutput:
    return SprintPlanOutput(sprints=[
        SprintDefinition(goal="Accounts", user_value="v", criteria=["AC-1", "AC-2"]),
        SprintDefinition(goal="Notes", user_value="v", criteria=["AC-3", "AC-4"], dependencies=["Sprint 1"]),
        SprintDefinition(goal="Search", user_value="v", criteria=["AC-5", "AC-6"]),
    ])


def _suite(root: Path, outcomes: dict[str, list[str]]) -> None:
    """The locked suite with each criterion's tests failing with the messages given ("" passes)."""
    (root / ".project-directory").write_text("notes\n")
    suite.save_criteria(root, number(BRIEF))
    spec = root / "notes" / "acceptance" / "notes.spec.js"
    spec.parent.mkdir(parents=True, exist_ok=True)
    names = [f"[{item}] t{k}" for item, messages in outcomes.items() for k in range(len(messages))]
    spec.write_text("".join(f"test('{name}', ()=>{{}});\n" for name in names))
    suite.lock(root)
    report = junit.Report(found=True, tests=[
        junit.TestResult(name=f"[{item}] t{k}", outcome="failed" if message else "passed", message=message)
        for item, messages in outcomes.items() for k, message in enumerate(messages)
    ])
    suite._judged(root, suite.AcceptanceResult(ran=True, command="npm run test:acceptance", report=report), True)


def _stuck(root: Path, chained: dict[str, Any] | None, measured: dict[str, list[str]] = MOSTLY_GREEN,
           **extra: Any) -> dict[str, Any]:
    _suite(root, measured)
    state = {"repository": SimpleNamespace(root_path=str(root)), "sprint_plan": _plan(), "current_sprint_index": 0,
             "sprint_replan_count": 1, "escalation": {"error": STUCK}, **extra}
    return {**state, "chained_parts": chained} if chained is not None else state


# --- A stuck sprint of a part ------------------------------------------------------------------------------------------

#: The part's last sprint: everything passes but one test of sign-in, which the interface it hands on names.
LAST_STUCK_ON_SIGN_IN = {**LAST_STUCK, "AC-2": ["", "assert 400 == 422"], "AC-6": [""]}


@pytest.mark.parametrize("sprint, measured", [(0, MOSTLY_GREEN), (2, LAST_STUCK_ON_SIGN_IN)],
                         ids=["a sprint later sprints build on", "the part's last sprint"])
def test_a_stuck_sprint_of_a_part_failing_what_its_interface_names_is_planned_again_rather_than_deferred(
        tmp_path, switched_on, sprint, measured):
    update = escalation.escalation(_stuck(tmp_path, A_PART, measured, current_sprint_index=sprint), CONFIG, None)

    assert update["stage"] == "technical_lead"
    assert suite.deferred(tmp_path) == {}
    assert "one part of a brief built in parts" in " ".join(update["revision_comments"])
    assert "AC-2" in " ".join(update["revision_comments"])
    assert update["decisions"][-1]["affects"] == ["AC-2"]


def test_a_part_s_stuck_sprint_failing_what_its_interface_does_not_name_defers_it_as_any_run_does(
        tmp_path, switched_on):
    """LF.2448: the old rule planned it again and then stopped the part, for a criterion nothing after it needs."""
    update = escalation.escalation(_stuck(tmp_path, A_PART, LAST_STUCK, current_sprint_index=2), CONFIG, None)

    assert update["stage"] != "technical_lead" and update["stage"] != "failed"
    assert "AC-6" in suite.deferred(tmp_path)


def test_a_part_s_sprint_stuck_again_after_its_re_plan_stops_without_deferring(tmp_path, switched_on):
    update = escalation.escalation(_stuck(tmp_path, A_PART, foundation_replanned_sprints=[0]), CONFIG, None)

    assert update["stage"] == "failed" and "Not deliverable" in update["error"]
    assert suite.deferred(tmp_path) == {}


@pytest.mark.parametrize("chained, on", [(A_PART, False), (A_CUT_REFUSED, True), (None, True)],
                         ids=["a part with the switch off", "a brief whose cut was refused", "a whole run"])
def test_any_other_run_defers_a_criterion_nothing_later_needs_as_before(tmp_path, monkeypatch, chained, on):
    monkeypatch.setenv("MEDIUM_BRIEF_AS_CHAINED_PARTS", "on" if on else "off")

    update = escalation.escalation(_stuck(tmp_path, chained), CONFIG, None)

    assert update["stage"] == "sprint_advance"
    assert "AC-2" in suite.deferred(tmp_path)


# --- A part released with a criterion deferred -----------------------------------------------------------------------

def _cut(root: Path) -> None:
    from app.documents import DocumentContent

    document = DocumentContent(source_path="brief.md", source_type="markdown", text=CHAINED_BRIEF, truncated=False)
    state = {"document": document, "repository": SimpleNamespace(root_path=str(root)),
             "fit": run_fit.at_the_start(CHAINED_BRIEF), "stage": "product_manager"}
    chained_parts.at_intake(state, None, run_id="run-a", root=root, ask=answering(reply()))


@pytest.fixture
def a_measured_model(monkeypatch, tmp_path):
    monkeypatch.setattr("app.stacks.support_matrix.the_model_and_its_tier", lambda: ("a-model", "standard"))
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))


def test_a_part_released_with_a_criterion_deferred_is_held_and_no_next_part_starts_on_it(
        tmp_path, switched_on, a_measured_model):
    _cut(tmp_path)
    suite.save_criteria(tmp_path, number(BRIEF), {"AC-2": "could not be made to pass"})

    plan = chained_parts.settle(tmp_path, "run-a", delivered=True)

    first = plan["parts"][0]
    assert first["outcome"] == chained_parts.PARTIAL
    assert first["why"].startswith("AC-2 deferred")
    assert chained_parts.next_part(plan)["part"] == 1, "built once more, never built on"


@pytest.mark.parametrize("deferred", [
    {"AC-1": "no automated test can check the container file the brief asks for"},
    {"AC-3": "could not be made to pass after fixes and re-planning (assert 404 == 201)"},
], ids=["one QA judged no automated test can check", "a failed criterion the interface does not name"])
def test_a_part_released_with_a_cut_its_interface_does_not_need_is_gone_on_from_and_says_the_cut(
        tmp_path, switched_on, a_measured_model, deferred):
    """LF.2448: the old settle held the part for any deferral, so the chain stopped at its first part."""
    _cut(tmp_path)
    suite.save_criteria(tmp_path, number(BRIEF), deferred)
    [(criterion, why)] = deferred.items()

    plan = chained_parts.settle(tmp_path, "run-a", delivered=True)

    assert chained_parts.goes_on(plan["parts"][0]["outcome"])
    assert chained_parts.next_part(plan)["part"] == 2
    listed = next(line for line in chained_parts.said(plan) if line.startswith("- Part 1"))
    assert f"{chained_parts.CUTS_SAID}: {criterion}: {why}" in listed


def test_a_part_released_with_nothing_deferred_is_delivered(tmp_path, switched_on, a_measured_model):
    _cut(tmp_path)
    suite.save_criteria(tmp_path, number(BRIEF))

    plan = chained_parts.settle(tmp_path, "run-a", delivered=True)

    assert plan["parts"][0]["outcome"] == chained_parts.DELIVERED
    assert chained_parts.next_part(plan)["part"] == 2


def test_what_a_model_and_a_person_read_of_the_rule_avoids_the_banned_words():
    from app.graph import foundation

    lines = [chained_parts.NO_DEFERRAL_SAID, chained_parts.HELD_SAID,
             foundation.replan_guidance(1, "Accounts", ["AC-2"], [chained_parts.NO_DEFERRAL_SAID])]

    assert all(not BANNED.search(line) for line in lines)
