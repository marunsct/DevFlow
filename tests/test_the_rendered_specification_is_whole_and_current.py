"""The rendered specification says something in each required section, holds no leaked markup, and is the approved one
(LF.2114).

Measured on a medium run: `docs/technical_specification.md` held 349 words, 19 headings with nothing under them and a
leaked tool-call marker; it was written before the last seven review rounds and never again, so every later reader saw
a hollow, stale draft.
"""
from __future__ import annotations

import re

from workflow_nodes import a_design_finding, a_specification, an_architect, an_architect_state, an_architecture_review

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
LEAKED = "Notes over HTTP.\n</function>\n</tool_call><tool_call>\nfunction=TechnicalSpecificationOutput>"


def test_a_section_with_leaked_markup_is_sent_back_once(tmp_path):
    update, _, _ = an_architect(an_architect_state(tmp_path), a_specification(product_scope=LEAKED))

    assert update["stage"] == "principal_architect"
    comment = " ".join(update["revision_comments"])
    assert "Product Scope" in comment and "</tool_call>" in comment


def test_a_required_section_that_renders_as_nothing_is_sent_back(tmp_path):
    update, _, _ = an_architect(an_architect_state(tmp_path), a_specification(component_boundaries=["  ", "​"]))

    assert update["stage"] == "principal_architect"
    assert "Component Boundaries: empty" in " ".join(update["revision_comments"])


def test_still_hollow_after_the_send_back_the_run_goes_on_with_the_fault_recorded(tmp_path):
    state = an_architect_state(tmp_path, rendered_specification_sent_back=True, decisions=[])

    update, _, _ = an_architect(state, a_specification(product_scope=LEAKED))

    assert update["stage"] == "architecture_review"
    assert "Product Scope" in update["decisions"][-1]["rationale"]


def test_a_whole_specification_goes_to_its_review(tmp_path):
    update, _, _ = an_architect(an_architect_state(tmp_path), a_specification())

    assert update["stage"] == "architecture_review" and not update.get("rendered_specification_sent_back")


def test_the_approved_specification_is_written_again(tmp_path):
    from app.agents.architecture_reviewer import ArchitectureReviewOutput

    stale = tmp_path / "docs" / "technical_specification.md"
    stale.parent.mkdir(parents=True)
    stale.write_text("# Technical Specification\n## Product Scope\n\n## Component Boundaries\n")

    update, _ = an_architecture_review(
        tmp_path, ArchitectureReviewOutput(status="approved", findings=[]),
        state={"technical_specification": a_specification(product_scope="Notes kept over HTTP, as approved."),
               "decisions": []},
        patches={"app.graph.workflow._review_enabled": lambda state, point: False})

    assert update["stage"] == "scaffold"
    assert "Notes kept over HTTP, as approved." in stale.read_text()


def test_a_specification_sent_back_by_its_review_is_not_written_as_approved(tmp_path):
    from app.agents.architecture_reviewer import ArchitectureReviewOutput

    stale = tmp_path / "docs" / "technical_specification.md"
    stale.parent.mkdir(parents=True)
    stale.write_text("the draft\n")

    update, _ = an_architecture_review(
        tmp_path, ArchitectureReviewOutput(status="changes_required", findings=[a_design_finding("blocking")]),
        state={"technical_specification": a_specification(product_scope="Not approved yet."), "decisions": []},
        patches={"app.graph.workflow._review_enabled": lambda state, point: False})

    assert update["stage"] != "scaffold" and stale.read_text() == "the draft\n"


def test_the_repair_request_holds_no_product_words():
    from app.graph.nodes.specification import RENDERED_REPAIR

    assert not BANNED.search(RENDERED_REPAIR)
