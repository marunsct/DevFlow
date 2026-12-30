"""A work order closes on a proof: its stated change is looked for before the milestone review (plan item 3, arm C;
`WORK_ORDERS_PROVED_BEFORE_THE_REVIEW`, LF.2348, LF.2445).

Measured in five families: "work order N of the milestone was not performed" - the planned repair was never made and
nothing checked that it was, so the review found it a round later or the product shipped without it. With the switch
on, each order's files are looked for (there, and changed this sprint) and the names its interfaces state are looked
for in them; an order not performed goes back to the lead once, then is recorded. The model is stubbed at its edge; the
workspace is a real temporary folder.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from app.agents.technical_lead import MilestonePlanOutput, SpecialistTask
from app.graph import findings_on_a_check as arm
from app.graph.workflow import start_workflow
from test_graph_routing import (  # noqa: F401 - `agents` is a fixture
    ScriptedAgents,
    _approved_review,
    _document,
    _graph,
    _milestone_review,
    _repository,
    _script_through_architecture,
    _security_review,
    _specialist,
    _sprint_plan,
    agents,
    responds_with,
)

SWITCH = "WORK_ORDERS_PROVED_BEFORE_THE_REVIEW"
BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


def _order(files: list[str], interfaces: list[str] = (), description: str = "Add booking of a slot") -> Any:
    return SimpleNamespace(specialist_role="backend", title="Book a slot", task_description=description,
                           files=list(files), interfaces=list(interfaces))


def test_an_order_whose_named_file_is_not_in_the_workspace_was_not_performed(tmp_path: Path) -> None:
    assert "`src/booking.py`" in arm.why_not_performed(_order(["src/booking.py"]), tmp_path, "", [])


def test_an_order_whose_files_did_not_change_this_sprint_was_not_performed(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "booking.py").write_text("def book_slot(slot):\n    return slot\n")

    why = arm.why_not_performed(_order(["src/booking.py"]), tmp_path, "", ["src/other.py"])

    assert why == "none of the files it names changed in this sprint"


def test_an_order_whose_stated_names_are_in_none_of_its_files_was_not_performed(tmp_path: Path) -> None:
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "src").mkdir()
    (tmp_path / "app" / "src" / "booking.py").write_text("def list_slots():\n    return []\n")

    why = arm.why_not_performed(_order(["src/booking.py"], ["`book_slot(slot)` returns the booking",
                                                            "POST /slots/{id}/book -> 201"]),
                                tmp_path, "app", ["app/src/booking.py"])

    assert why.startswith("none of the names its interfaces state")
    assert "`book_slot`" in why


@pytest.mark.parametrize("interfaces", [["`book_slot(slot)` returns the booking"], ["POST /slots/{id}/book -> 201"], []])
def test_an_order_whose_change_is_there_was_performed(tmp_path: Path, interfaces: list[str]) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "booking.py").write_text(
        "@route('/slots/<id>/book')\ndef book_slot(slot):\n    return slot\n")

    assert arm.why_not_performed(_order(["src/booking.py"], interfaces), tmp_path, "", ["src/booking.py"]) == ""


def test_an_order_that_takes_a_file_away_is_not_held_to_it(tmp_path: Path) -> None:
    order = _order(["src/old_store.py"], description="Remove the old store module")

    assert arm.why_not_performed(order, tmp_path, "", []) == ""


def _plan_naming(path: str) -> MilestonePlanOutput:
    return MilestonePlanOutput(
        selected_sprint_goal="Sprint 1: booking",
        delegated_tasks=[SpecialistTask(specialist_role="testing", title="Book a slot", task_description="build it",
                                        acceptance_criteria=["works"], files=[path],
                                        interfaces=["`book_slot(slot)` returns the booking"])],
        review_task_assignments=["change -> task 1"],
    )


def test_an_order_not_performed_goes_back_to_the_lead_once_then_is_recorded(
    agents: ScriptedAgents, tmp_path: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The old code went straight to the milestone review: the lead was never told the order was not carried out."""
    monkeypatch.setenv(SWITCH, "on")
    _script_through_architecture(agents, _approved_review())
    agents.script("scrum_master", [responds_with(_sprint_plan())])
    agents.script("technical_lead", [responds_with(_plan_naming("src/booking.py")),
                                     responds_with(_plan_naming("src/booking.py"))])
    agents.script("specialist_testing", [responds_with(_specialist()) for _ in range(12)])
    agents.script("security_reviewer", [responds_with(_security_review()) for _ in range(2)])
    agents.script("milestone_reviewer", [responds_with(_milestone_review())])

    state = start_workflow(_graph(), _document(), _repository(tmp_path), "run-order-not-performed")

    assert state["stage"] == "complete", state.get("error")
    told = agents.last_request_text("technical_lead")
    assert "were not performed" in told and "src/booking.py`, a file it names, is not in the workspace" in told
    assert len(agents.requests["technical_lead"]) == 2
    assert len(agents.requests["milestone_reviewer"]) == 1
    rows = [json.loads(line) for line in (tmp_path / arm.RECORD).read_text().splitlines()]
    assert [row["verdict"] for row in rows if row.get("source") == "work order"] == ["sent back", "recorded"]


def test_the_send_back_says_what_was_not_performed_in_plain_words(tmp_path: Path,
                                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(SWITCH, "on")
    state = {"repository": SimpleNamespace(root_path=str(tmp_path)), "current_sprint_index": 0,
             "milestone_plan": SimpleNamespace(delegated_tasks=[_order(["src/booking.py"])]),
             "milestone_revision_count": 0, "revision_comments": []}

    update = arm.orders_not_performed(state, [], most_revisions=3)

    assert update["stage"] == "technical_lead"
    assert not BANNED.search(update["revision_comments"][-1])
