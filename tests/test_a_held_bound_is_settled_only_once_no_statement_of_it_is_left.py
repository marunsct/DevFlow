"""A held design finding about a bound the brief never states is settled only once no statement of that bound is left
in what the builders read - the specification and its decisions (LF.2432).

Measured on a library answering when a shop next opens: the design review held a search cut at a day count the brief
never gives; the revision took it out of the sentences the check reads, the check no longer found it, and the finding
was "resolved" - while "the search is bounded at 7 days", "scan at most the 7 consecutive days" and a decision's record
"the next-opening search is bounded at 7 days and returns None" were still in the specification the builders read.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.agents.principal_architect import ArchitectureDecisionRecord, TechnicalSpecificationOutput
from app.graph import bounds_not_in_the_brief, design_gate, fast_design_gate, workflow
from workflow_nodes import a_specification, an_architecture_review

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
WINDOWED = json.loads((Path(__file__).parent / "captured" /
                       "a-specification-cutting-a-search-at-a-day-count-the-brief-never-gives.json").read_text())
_LISTS = {name for name, field in TechnicalSpecificationOutput.model_fields.items() if field.annotation == list[str]}
BRIEF = SimpleNamespace(text=WINDOWED["brief"])


def _decision(text: str) -> ArchitectureDecisionRecord:
    return ArchitectureDecisionRecord(title="ADR-03 next-opening search", context="A shop may never open again.",
                                      alternatives=["walk at most 14 days and return None"], decision=text,
                                      rationale="Every search ends.")


#: The revision the run took: the check's own sentences reworded, the bound still stated three times.
REWORDED = a_specification(
    data_flows=["- Search bound: the search is bounded at 8 days."],
    reliability_and_observability=["- The walk scans at most the 8 consecutive days after the queried day."],
    decisions=[_decision("The next-opening search is bounded at 8 days and returns None")])
#: A revision that takes the bound out everywhere.
LOSSLESS = a_specification(
    data_flows=["- The walk goes on day by day until an opening is found; a week with no opening day gives None."],
    decisions=[_decision("The next-opening search ends when the week has no opening day, and returns None then")])


def _two_reviews(tmp_path, monkeypatch, revised, *, fast=False):
    """The design review of the captured specification, then of `revised`; the second review's update."""
    monkeypatch.setenv("SPEC_BOUNDS_NOT_IN_THE_BRIEF", "on")
    monkeypatch.setenv("FAST_DESIGN_GATE_ON_PRODUCT_BREAKING", "on")
    patches = {"app.graph.workflow._a_bound_the_brief_never_states": workflow._a_bound_the_brief_never_states,
               "app.graph.workflow._fast_delivery": lambda: fast}
    first = a_specification(**{name: lines for name, lines in WINDOWED["specification"].items() if name in _LISTS})
    state = {"technical_specification": first, "document": BRIEF, "architecture_revision_count": 0, "decisions": []}
    update, _ = an_architecture_review(tmp_path, workflow.ArchitectureReviewOutput(status="approved", findings=[]),
                                       state=state, patches=patches)
    assert update["stage"] == "principal_architect"
    state = {**state, **update, "technical_specification": revised, "architecture_revision_count": 1}
    update, _ = an_architecture_review(tmp_path, workflow.ArchitectureReviewOutput(status="approved", findings=[]),
                                       state=state, patches=patches)
    return update


def _the_bound_s_entry(update, key):
    [entry] = [entry for entry in update[key]["findings"] if entry.get("source") == "bounds"]
    return entry


@pytest.mark.parametrize("fast, key", [(False, design_gate.KEY), (True, fast_design_gate.KEY)],
                         ids=["thorough", "fast"])
def test_a_bound_still_stated_in_other_words_and_in_a_decision_keeps_the_finding_open(tmp_path, monkeypatch, fast, key):
    update = _two_reviews(tmp_path, monkeypatch, REWORDED, fast=fast)

    assert _the_bound_s_entry(update, key)["status"] == "open"
    assert update["stage"] == "principal_architect"
    finding = update["architecture_review"].findings[-1]
    for quoted in ("bounded at 8 days.", "scans at most the 8 consecutive days", "bounded at 8 days and returns None"):
        assert quoted in finding.description
    assert "decisions" in finding.description
    assert not BANNED.search(finding.description + finding.required_remediation + finding.evidence)


@pytest.mark.parametrize("fast, key", [(False, design_gate.KEY), (True, fast_design_gate.KEY)],
                         ids=["thorough", "fast"])
def test_a_bound_taken_out_everywhere_settles_the_finding(tmp_path, monkeypatch, fast, key):
    update = _two_reviews(tmp_path, monkeypatch, LOSSLESS, fast=fast)

    assert _the_bound_s_entry(update, key)["status"] == "resolved"


def test_a_rejected_alternative_is_not_a_statement_left():
    held = "The specification sets a bound the brief never states: a search window (14) past which the answer is none"

    assert bounds_not_in_the_brief.statements_left(held, LOSSLESS) == []
    assert bounds_not_in_the_brief.statements_left(held.replace("(14)", "(8)"), REWORDED)


def test_a_bound_kept_as_an_assumption_the_owner_sees_is_not_a_statement_left():
    held = "The specification sets a bound the brief never states: a search window (8) past which the answer is none"
    kept = a_specification(decisions=[_decision(
        "Assumption for the owner: the brief is silent on how far to look, so the search is bounded at 8 days")])

    assert bounds_not_in_the_brief.statements_left(held, kept) == []
