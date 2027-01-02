"""A specification revised once is decided by deterministic gates, not reviewed again (LR.42 D3, `ONE_DESIGN_REVIEW`).

Every run of two families escalated at the second design review, which raised findings the first had not. With the
switch on, after one revision the workflow's own design checks decide: nothing open approves it, anything open goes to the design escalation as known risks.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

import pytest

from app.graph import one_design_review, workflow

BRIEF = "# Notes\n\n- Notes with tags.\n"


@pytest.fixture(autouse=True)
def _fast_delivery(monkeypatch):
    """The switch decides in fast delivery; thorough delivery reviews every revision (`app.graph.design_gate`)."""
    monkeypatch.setattr(workflow, "_fast_delivery", lambda: True)


def _specification(**sections):
    base = {"product_scope": "A notes service.", "deployment": ["Runs in one container."],
            "reliability_and_observability": ["Errors are logged as JSON."], "open_questions": []}
    return SimpleNamespace(**{**base, **sections})


def _state(tmp_path, specification, revisions=1):
    return {"document": SimpleNamespace(text=BRIEF), "architecture_revision_count": revisions,
            "technical_specification": specification, "repository": SimpleNamespace(root_path=str(tmp_path)),
            "decisions": [], "architecture_review": SimpleNamespace(findings=["one", "two"])}


#: One command given two results by the order of its options: a design check still finds it after the revision.
TWO_RESULTS = _specification(interface_contract=["AC-1 command tool <file> --all -> stdout 'one' exit 0",
                                                 "AC-2 command tool --all <file> -> stdout 'two' exit 0"])
LINES = "\n".join(TWO_RESULTS.interface_contract)


def test_on_after_one_revision_open_points_go_to_the_design_escalation(monkeypatch, tmp_path):
    monkeypatch.setenv("ONE_DESIGN_REVIEW", "on")
    decided = workflow._decided_after_one_revision(_state(tmp_path, TWO_RESULTS), LINES)
    assert decided["stage"] == "escalation"
    assert decided["escalation"]["kind"] == "design"
    assert any("order of its options" in point for point in decided["escalation"]["findings"])
    assert one_design_review.SAID in decided["escalation"]["error"]


def test_off_or_before_any_revision_the_review_runs_as_before(monkeypatch, tmp_path):
    monkeypatch.setenv("ONE_DESIGN_REVIEW", "on")
    assert workflow._decided_after_one_revision(_state(tmp_path, TWO_RESULTS, revisions=0), "x") is None
    monkeypatch.setenv("ONE_DESIGN_REVIEW", "off")
    assert workflow._decided_after_one_revision(_state(tmp_path, TWO_RESULTS), "x") is None


def test_the_node_decides_a_revised_specification_without_asking_the_reviewer(monkeypatch, tmp_path):
    from workflow_nodes import an_architecture_review

    monkeypatch.setenv("ONE_DESIGN_REVIEW", "on")
    decided = workflow._decided_after_one_revision

    update, asked = an_architecture_review(
        tmp_path, SimpleNamespace(status="needs_revision", findings=[]),
        state={"architecture_revision_count": 1, "decisions": [], "document": SimpleNamespace(text=BRIEF)},
        patches={"app.graph.workflow._decided_after_one_revision": decided,
                 "app.graph.workflow._record_document": lambda *args, **kwargs: None,
                 "app.graph.workflow._review_enabled": lambda state, point: False})

    assert update["stage"] == "scaffold" and update["architecture_review"].status == "approved"
    assert one_design_review.SAID in update["decisions"][-1]["rationale"]
    assert asked == []


def test_the_words_it_writes_name_no_product_word(monkeypatch, tmp_path):
    monkeypatch.setenv("ONE_DESIGN_REVIEW", "on")
    decided = workflow._decided_after_one_revision(_state(tmp_path, TWO_RESULTS), LINES)
    text = " ".join([one_design_review.SAID, decided["escalation"]["error"], *decided["escalation"]["findings"]])
    for word in ("task", "tasks", "to-do", "todo", "button", "click", "checkbox"):
        assert not re.search(rf"\b{re.escape(word)}\b", text, re.IGNORECASE), word
