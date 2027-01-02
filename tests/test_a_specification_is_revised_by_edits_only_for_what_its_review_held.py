"""After its review the specification is revised by edits, and only for the findings held as product-breaking
(`SPECIFICATION_REVISED_BY_EDITS`).

Measured over 156 runs: the architect wrote a median of 61,000 tokens after the design review against 47,000 for the
first draft, whatever the size of the findings; in 92 of them the review held nothing, and the revision still took 924
call-minutes.
"""
from __future__ import annotations

import json
import re
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage

from app.agents.architecture_reviewer import ArchitectureReviewFinding, ArchitectureReviewOutput, EarlierFindingAnswer
from app.agents.principal_architect import ArchitectureDecisionRecord
from app.decisions import render
from app.graph import specification_edits
from workflow_nodes import (
    a_builder, a_lead, a_plan, a_scripted_model, a_specification, a_work_order, an_architect, an_architect_state,
    an_architecture_review, run_node,
)

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

BREAKING = ArchitectureReviewFinding(
    severity="blocking", evidence="deployment",
    description="No step creates the DATA_DIR directory, so the first write fails.",
    required_remediation="State that the service creates the data folder before it opens its store.")
OF_THE_DOCUMENT = ArchitectureReviewFinding(
    severity="major", evidence="file_plan",
    description="The file plan does not say which module owns the clock.",
    required_remediation="Name the module that owns the clock.")

SPECIFICATION = a_specification(
    deployment=["One process, started by the harness.", "The store is a file in DATA_DIR."],
    data_flows=["A note is written to the store.", "A note is read from the store."],
    acceptance_criteria=["AC-1 A note can be saved.", "AC-2 A saved note is listed.", "AC-3 A note can be deleted."],
    test_cases=["test_AC_1_saved: save a note", "test_AC_2_listed: list the notes", "test_AC_3_deleted: delete it"],
    decisions=[ArchitectureDecisionRecord(title="Store", context="Notes outlive a restart.",
                                          decision="One file.", rationale='The brief asks for "no database".')],
)


def _edit(search: str, replace: str) -> str:
    return f"<<<<<<< SEARCH\n{search}\n=======\n{replace}\n>>>>>>> REPLACE"


CREATES_THE_FOLDER = _edit("The store is a file in DATA_DIR.",
                           "The service creates DATA_DIR when it is missing. The store is a file in it.")


@pytest.fixture(autouse=True)
def _fast_gate(monkeypatch):
    monkeypatch.setenv("FAST_DESIGN_GATE_ON_PRODUCT_BREAKING", "on")
    monkeypatch.setenv("ONE_DESIGN_REVIEW", "on")
    monkeypatch.setenv("DESIGN_REVISION_CROSS_CHECKED", "on")
    monkeypatch.setenv("SPECIFICATION_REVISED_BY_EDITS", "on")


def _reviewed(tmp_path, *findings, status="changes_required", state=None, answers=(), **patches):
    review = ArchitectureReviewOutput(
        status=status, findings=list(findings), approval_conditions=["Keep the store in one file."],
        earlier_findings=[EarlierFindingAnswer(number=n, resolved=r) for n, r in answers])
    made = {"architecture_revision_count": 0, "decisions": [], "technical_specification": SPECIFICATION,
            **(state or {})}
    update, _ = an_architecture_review(tmp_path, review, state=made, patches={
        "app.graph.workflow._fast_delivery": lambda: True, **patches})
    return {**made, **update}


def _revised(tmp_path, *replies, findings=(BREAKING, OF_THE_DOCUMENT), **state):
    """The architect's visit after a review that raised `findings`: (its update, the requests the model was sent)."""
    model = a_scripted_model(*[AIMessage(content=reply) for reply in replies])
    update, asked_whole, _ = an_architect(
        an_architect_state(tmp_path, **{**_reviewed(tmp_path, *findings), **state}), SPECIFICATION, fast=True,
        patches={"app.models.build_default_chat_model": lambda *args, **kwargs: model})
    assert asked_whole == []
    return update, model


def _sections(**sections) -> str:
    return json.dumps(sections)


# --- what goes back ---


def test_a_review_that_holds_nothing_sends_nothing_back(tmp_path):
    state = _reviewed(tmp_path, OF_THE_DOCUMENT)

    assert state["stage"] == "scaffold"
    assert state.get("architecture_revision_count") == 0
    assert "which module owns the clock" in state["design_review_notes"][0]
    assert "which module owns the clock" in (tmp_path / "docs" / "architecture_review.md").read_text()
    assert specification_edits.SAID in render(state["decisions"])


@pytest.mark.parametrize("worker", [None, 0], ids=["one after another", "side by side"])
def test_the_builders_are_given_the_notes(tmp_path, worker):
    state = _reviewed(tmp_path, OF_THE_DOCUMENT)

    _, asked = a_builder(tmp_path, [a_work_order("backend", "Write the store", ["app/store.py"])], worker=worker,
                         state={"design_review_notes": state["design_review_notes"]})

    assert "which module owns the clock" in asked[0]
    assert "the brief and the interface contract" in asked[0]


def test_the_lead_plans_with_the_notes(tmp_path):
    order = a_work_order("backend", "Write the store", ["app/store.py"])

    _, asked = a_lead(tmp_path, a_plan(order), state={"design_review_notes": ["No module owns the clock."]})

    assert "No module owns the clock." in asked["requests"][0]


def test_the_sprints_are_planned_with_the_notes(tmp_path):
    from app.agents.scrum_master import SprintDefinition, SprintPlanOutput

    asked = []

    def gated(state, config, *, initial_request, output_key, **kwargs):
        asked.append(initial_request["messages"][-1]["content"])
        return {output_key: SprintPlanOutput(sprints=[SprintDefinition(goal="Users can keep notes", user_value="v")])}

    run_node("scrum_master", {
        "repository": SimpleNamespace(root_path=str(tmp_path)), "technical_specification": SPECIFICATION,
        "product_intake": {"product_name": "Notes"}, "design_review_notes": ["No module owns the clock."],
    }, str(tmp_path), {
        "app.graph.workflow.create_scrum_master_agent": lambda **kwargs: None,
        "app.graph.workflow.build_sprint_planning_request":
            lambda *args, **kwargs: {"messages": [{"role": "user", "content": "Plan the sprints."}]},
        "app.graph.workflow._run_gated_agent": gated,
    })

    assert "No module owns the clock." in asked[0]


def test_only_the_held_finding_reaches_the_architect_and_the_other_is_kept(tmp_path):
    update, model = _revised(tmp_path, CREATES_THE_FOLDER)

    request = str(model.requests[0]["messages"][-1].content)
    assert "No step creates the DATA_DIR directory" in request
    assert "owns the clock" not in request
    assert "owns the clock" in _reviewed(tmp_path, BREAKING, OF_THE_DOCUMENT)["design_review_notes"][0]
    assert update["stage"] == "architecture_review"


def test_a_note_the_next_review_finds_resolved_is_dropped(tmp_path):
    first = _reviewed(tmp_path, BREAKING, OF_THE_DOCUMENT)

    second = _reviewed(tmp_path, status="approved", answers=[(1, True), (2, True)], state=first)

    assert second["stage"] == "scaffold"
    assert second["design_review_notes"] == []


def test_a_check_whose_finding_is_kept_as_a_note_does_not_ask_for_a_review_of_the_revision(tmp_path):
    """The reviewer approved and two of the workflow's checks found something: only the held one is sent back, so only
    it is asked again of the revision."""
    state = _reviewed(tmp_path, status="approved", **{
        "app.graph.workflow._a_bound_the_brief_never_states": lambda state, spec: BREAKING,
        "app.graph.workflow._contract_lines_nothing_can_read": lambda state: OF_THE_DOCUMENT,
    })

    assert state["stage"] == "principal_architect"
    assert state["approved_but_for_the_harness"] == ["bounds"]


def test_many_long_notes_are_all_there_each_cut_to_its_share():
    notes = [f"[major] Finding {n}. " + "word " * 400 for n in range(8)]

    section = specification_edits.notes_section({"design_review_notes": notes})

    assert all(f"Finding {n}." in section for n in range(8))
    assert len(section) < 5_000


# --- the edits ---


def test_an_edit_changes_its_part_and_nothing_else(tmp_path):
    update, model = _revised(tmp_path, CREATES_THE_FOLDER)

    revised = update["technical_specification"]
    assert revised.deployment == ["One process, started by the harness.",
                                  "The service creates DATA_DIR when it is missing. The store is a file in it."]
    assert revised.model_copy(update={"deployment": SPECIFICATION.deployment}) == SPECIFICATION
    assert len(model.requests) == 1
    assert f"{specification_edits.SAID}: by edits" in render(update["decisions"])


def test_an_entry_is_added_removed_and_a_decision_changed():
    reply = "\n".join([
        _edit("[[data_flows 2]]\nA note is read from the store.",
              "[[data_flows 2]]\nA note is read from the store.\n\n[[data_flows new]]\nA note is deleted from the store."),
        _edit("[[deployment 1]]\nOne process, started by the harness.\n", ""),
        _edit(' "decision": "One file.",', ' "decision": "One file per note.",'),
    ])

    revised, _ = specification_edits.revised_by_edits(SPECIFICATION, "- change it", _a_model(reply), "")

    assert revised.data_flows == ["A note is written to the store.", "A note is read from the store.",
                                  "A note is deleted from the store."]
    assert revised.deployment == ["The store is a file in DATA_DIR."]
    assert [(d.title, d.decision, d.rationale) for d in revised.decisions] == [
        ("Store", "One file per note.", 'The brief asks for "no database".')]


def _a_model(*replies):
    return a_scripted_model(*[AIMessage(content=reply) for reply in replies])


@pytest.mark.parametrize("refused, why", [
    (_edit("The store is a table.", "The store is a file."), "Could not find that SEARCH text"),
    (_edit("the store.", "the file."), "appears 2 times"),
    ("The specification is right as it is.", "held no edit"),
    (CREATES_THE_FOLDER + "\n<<<<<<< SEARCH\nOne process, started", "not complete"),
    (_edit(' "title": "Store",', ' "title": "Store'), "cannot be read"),
    (_edit("[[data_flows 2]]", "[[data_flow 2]]"), "no section `data_flow`"),
], ids=["matches nothing", "matches twice", "no edit", "cut off", "a broken decision", "an unknown section"])
def test_edits_that_cannot_be_made_are_told_back_once_and_put_right(refused, why):
    model = _a_model(refused, CREATES_THE_FOLDER)

    revised, _ = specification_edits.revised_by_edits(SPECIFICATION, "- change it", model, "")

    assert why in str(model.requests[1]["messages"][-1].content)
    assert "creates DATA_DIR" in revised.deployment[1]


def test_edits_refused_twice_leave_the_sections_to_be_written_again(tmp_path):
    wrong = _edit("The store is a table.", "The store is a file.")
    again = ["The service creates DATA_DIR.", "The store is a file in it."]

    update, model = _revised(tmp_path, wrong, wrong, _sections(sections=["deployment"]), _sections(deployment=again))

    assert update["technical_specification"].deployment == again
    assert len(model.requests) == 4
    assert f"{specification_edits.SAID}: its sections written again" in render(update["decisions"])


def test_a_section_the_edits_now_contradict_is_brought_into_line():
    specification = SPECIFICATION.model_copy(update={"function_contracts": ["start(port): listens; No graceful shutdown"]})
    model = _a_model(_edit("One process, started by the harness.", "Graceful shutdown on SIGTERM: close, then exit 0."),
                     _sections(function_contracts=["start(port): listens; graceful shutdown on SIGTERM"]))

    revised, _ = specification_edits.revised_by_edits(specification, "- say what graceful shutdown does", model, "")

    assert revised.function_contracts == ["start(port): listens; graceful shutdown on SIGTERM"]
    assert revised.deployment[0] == "Graceful shutdown on SIGTERM: close, then exit 0."


# --- no criterion lost ---


@pytest.mark.parametrize("edit", [
    _edit("[[acceptance_criteria 2]]\nAC-2 A saved note is listed.\n", ""),
    _edit("test_AC_2_listed: list the notes", "test_listed: list the notes"),
    _edit("AC-2 A saved note is listed.\n\n[[acceptance_criteria 3]]\nAC-3 A note can be deleted.",
          "AC-2 A note can be deleted.\n\n[[acceptance_criteria 3]]\nAC-3 A saved note is listed."),
], ids=["lost", "its test no longer names it", "renumbered"])
def test_an_edit_that_loses_or_renumbers_a_criterion_is_not_kept(edit):
    revised, why = specification_edits.revised_by_edits(SPECIFICATION, "- change it", _a_model(edit), "")

    assert revised is None
    assert "criterion" in why


def test_a_criterion_with_no_number_is_not_lost_either():
    unnumbered = SPECIFICATION.model_copy(update={
        "acceptance_criteria": ["A note can be saved.", "The list shows the newest first."]})

    revised, _ = specification_edits.revised_by_edits(
        unnumbered, "- change it", _a_model(_edit("The list shows the newest first.", "")), "")

    assert revised is None


def test_a_criterion_may_be_reworded_and_one_the_brief_does_not_have_taken_out():
    edits = "\n".join([_edit("AC-1 A note can be saved.", "AC-1 A note can be saved with a title."),
                       _edit("[[acceptance_criteria 3]]\nAC-3 A note can be deleted.\n", ""),
                       _edit("[[test_cases 3]]\ntest_AC_3_deleted: delete it\n", "")])

    revised, _ = specification_edits.revised_by_edits(
        SPECIFICATION, "- change it", _a_model(edits), "", of_the_brief=["AC-1", "AC-2"])

    assert revised.acceptance_criteria == ["AC-1 A note can be saved with a title.", "AC-2 A saved note is listed."]


# --- off, and elsewhere ---


def test_with_the_switch_off_every_finding_goes_back_and_sections_are_written_again(tmp_path, monkeypatch):
    monkeypatch.setenv("SPECIFICATION_REVISED_BY_EDITS", "off")

    assert _reviewed(tmp_path, OF_THE_DOCUMENT)["stage"] == "principal_architect"
    update, model = _revised(tmp_path, _sections(sections=["deployment"]), _sections(
        deployment=["Creates DATA_DIR."], file_plan=["notes-api/src/app.ts: routes and the clock"]))

    asked = [str(request["messages"][-1].content) for request in model.requests]
    assert all("owns the clock" in request and "SEARCH" not in request for request in asked)
    assert update["technical_specification"].deployment == ["Creates DATA_DIR."]
    assert "design_review_notes" not in update
    assert specification_edits.SAID not in render(update.get("decisions") or [])


def test_thorough_delivery_sends_every_finding_back(tmp_path):
    state = _reviewed(tmp_path, OF_THE_DOCUMENT, **{"app.graph.design_gate.applies": lambda: True})

    assert state["stage"] == "principal_architect"
    assert not state.get("design_review_notes")


def test_what_the_models_are_told_avoids_the_banned_words():
    told = [specification_edits.SYSTEM, specification_edits.revision_request("", "", ""),
            specification_edits.notes_section({"design_review_notes": ["A finding."]})]

    assert not [text for text in told if BANNED.search(text)]
