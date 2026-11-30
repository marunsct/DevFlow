"""A most length the specification holds a free-text field to, and the brief does not, is sent back at the design
review (OR.22).

Measured on a C# notes service (`tests/captured/a-specification-adding-a-length-limit-the-brief-never-sets.json`): a
specialist's advice "Limit the title field to a maximum of 1000 characters to prevent abusive payloads" was adopted
into the data shapes, contracts, error catalogue, criteria and a unit test. The release's round-trip probe found the
product refusing a long title only at a green round, the last of a sprint; a fixer's removal was reverted for breaking
the create, a unit test written from the limit had it put back, and the run was not deliverable with 9/9 hidden tests.
The check reads with the probe's own reader, so a limit the brief states is never one it names. Replayed on 374 stored
specifications: 41 hold a field so, among them 4 of the runs that lost the hidden long-text test.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace

from app.acceptance import interface_contract as ic
from app.graph import workflow
from workflow_nodes import a_specification, an_architecture_review

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
CAPTURED = json.loads((Path(__file__).parent / "captured"
                       / "a-specification-adding-a-length-limit-the-brief-never-sets.json").read_text())
SPECIFICATION = "\n".join(CAPTURED["specification_lines"])
BODIES = CAPTURED["bodies"]
BRIEF = CAPTURED["brief"]


def test_the_run_s_limits_are_named_with_their_words():
    found = dict(ic.limits_only_the_specification_sets([SPECIFICATION], BODIES, [BRIEF]))

    assert sorted(found) == ["body", "title"]
    assert "1000" in found["title"] and "10000" in found["body"]


def test_a_limit_the_brief_states_is_never_named():
    stated = BRIEF + "\n- A note's title is at most 1000 characters; a body of up to 10 KB.\n"

    assert ic.limits_only_the_specification_sets([SPECIFICATION], BODIES, [stated]) == []


def test_words_that_deny_a_limit_or_limit_only_the_request_hold_nothing():
    said = [
        "title - string, required, max length not specified by brief, example: 'Meeting notes'.",
        "body (string, optional, maximum length unlimited).",
        "Configures the JSON body parser with a size limit of 1 MB.",
        "Decline BE-5: title max 1000 characters, the brief sets no maximum.",
        "Whether title and body have maximum length limits -> resolved: none.",
    ]

    assert ic.limits_only_the_specification_sets(said, BODIES, [BRIEF]) == []
    assert ic.limits_only_the_specification_sets([SPECIFICATION], BODIES, []) == []


def _state(**more):
    return {"technical_specification": a_specification(data_contracts=CAPTURED["specification_lines"][8:10]),
            "document": SimpleNamespace(text=BRIEF), **more}


def test_the_design_review_sends_it_back_once(tmp_path):
    update, _ = an_architecture_review(
        tmp_path, workflow.ArchitectureReviewOutput(status="approved", findings=[]), state=_state(),
        patches={"app.graph.workflow._a_limit_the_brief_never_sets": workflow._a_limit_the_brief_never_sets})

    finding = update["architecture_review"].findings[-1]
    assert update["specification_limits_checked"] is True and update["stage"] == "principal_architect"
    assert finding.severity == "major" and "`body`, `title`" in finding.description
    assert "A limit the brief states stays" in finding.required_remediation
    assert not BANNED.search(finding.description + finding.required_remediation + finding.evidence)


def test_it_is_not_raised_twice_nor_on_the_last_revision():
    assert workflow._a_limit_the_brief_never_sets(_state(specification_limits_checked=True), SPECIFICATION) is None
    spent = workflow.MAX_ARCHITECTURE_REVISIONS - 1
    assert workflow._a_limit_the_brief_never_sets(_state(architecture_revision_count=spent), SPECIFICATION) is None
    assert workflow._a_limit_the_brief_never_sets(_state(), SPECIFICATION) is not None
