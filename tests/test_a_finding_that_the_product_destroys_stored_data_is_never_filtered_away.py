"""A review finding that the product destroys what a person stored keeps its severity through every review filter,
and one still open at the end reaches the release at the severity it was raised at (LF.2065-2066).

Measured on one run: the page sent a delete-everything request on each fresh visit, so a second computer erased the
person's list. The milestone review raised it as blocking; a filter made it minor because every test passed and it
named no criterion; the security review graded it medium; the next rounds' reviewer, shown it as a recorded risk,
called it minor itself; and the release, its verdict and its delivery notes said nothing. The product was delivered.
"""
from __future__ import annotations

import json
import re

import pytest

from app import completion_verdict
from app.agents.data_loss_findings import says_stored_data_is_destroyed
from app.agents.milestone_reviewer import MilestoneReviewFinding, MilestoneReviewOutput
from app.graph import open_findings_at_release

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

#: The measured finding's words, and others of the kind from stored reviews.
WIPES_ON_A_VISIT = ("Data destruction on first browser visit. public/main.js lines 391-394 send a DELETE /api/books "
                    "request when sessionStorage does not contain 'reading-list-initialized', which clears ALL books "
                    "from the database. A user who has books in their reading list and opens the page in a new browser "
                    "tab will lose every book.")


@pytest.mark.parametrize("text", [
    WIPES_ON_A_VISIT,
    "The startup() handler unconditionally resets all bookmarks to an empty list on every server start.",
    "src/app.js defines a DELETE /api/books route that clears the entire books table.",
    "A PUT with no body overwrites the existing note's body with an empty string, causing unintended data loss.",
    "Saving one record wipes every saved entry in the file.",
])
def test_a_finding_that_the_product_destroys_stored_data_is_read_as_one(text):
    assert says_stored_data_is_destroyed(text)


@pytest.mark.parametrize("text", [
    "NoteController.getNote(), updateNote(), and deleteNote() each catch all Exception types and answer 404.",
    "startEdit() hides all action controls including Delete when entering edit mode.",
    "At the end the spec checks the list is empty after deleting all its notes.",
    "beforeEach clears all records in the database, so the tests cannot run in parallel.",
    "The filter bar clears all filters when the page is resized.",
    "renderList() rebuilds the entire list markup on every add or delete.",
    "Dead CSS selector #filter-nav in public/styles.css.",
])
def test_a_finding_about_something_else_is_not(text):
    assert not says_stored_data_is_destroyed(text)


def _finding(severity: str, description: str) -> MilestoneReviewFinding:
    return MilestoneReviewFinding(severity=severity, category="correctness", description=description,
                                  affected_files=["public/main.js"], required_remediation="Remove the request.")


def test_a_green_sprint_is_still_sent_back_over_a_finding_that_the_product_destroys_stored_data(tmp_path, monkeypatch):
    from workflow_node_stubs import run_a_milestone_review

    monkeypatch.setenv("MILESTONE_EVIDENCE_GATE", "on")
    review = MilestoneReviewOutput(
        status="changes_required", acceptance_evidence="every test passes", documentation_reviewed=True,
        tests_reviewed=True,
        findings=[_finding("blocking", WIPES_ON_A_VISIT),
                  _finding("major", "The shutdown handler logs a vague message.")])

    seen = run_a_milestone_review(monkeypatch, tmp_path, review=review, overrides={
        "app.graph.workflow._where_each_test_command_stands": lambda root: {"npm test": True, "npx playwright test": True},
    })

    decided = seen.update["milestone_review"]
    assert decided.status == "changes_required"
    assert [f.severity for f in decided.findings] == ["blocking", "minor"]
    assert decided.findings[0].description == WIPES_ON_A_VISIT
    assert seen.update.get("milestone_revision_count") == 1, seen.update


def test_the_reviewer_is_told_destroying_stored_data_is_blocking_whatever_the_tests_say():
    told = MilestoneReviewFinding.model_fields["severity"].description
    assert "deleting, overwriting or losing" in told and "blocking whatever" in told
    assert not BANNED.search(told)


def _attempt(*findings: dict) -> dict:
    return {"sprint_index": 0, "status": "Completed", "findings": list(findings)}


def _open(severity: str, description: str, source: str = "milestone") -> dict:
    return {"round": 3, "source": source, "severity": severity, "description": description,
            "remediation": "Remove it.", "gating": False, "disposition": "known issue at release"}


def _filtered(root, before: str, after: str, text: str) -> None:
    path = root / ".harness" / "check-findings.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as out:
        out.write(json.dumps({"kind": "filtered", "check": "milestone:no_measure_holds", "round": 1,
                              "severity_before": before, "severity_after": after, "text": text}) + "\n")


def test_a_destroying_finding_once_blocking_reaches_the_release_at_its_severity_and_blocks_it(tmp_path):
    _filtered(tmp_path, "blocking", "minor", WIPES_ON_A_VISIT.replace("391-394", "381-384"))
    state = {"sprint_attempts": [_attempt(_open("minor", WIPES_ON_A_VISIT))]}

    lines = open_findings_at_release.at_release(state, tmp_path)

    assert len(lines) == 1
    assert "[blocking], recorded minor" in lines[0] and "clears ALL books" in lines[0]
    assert completion_verdict.verdict(lines) == completion_verdict.NOT_DELIVERABLE
    assert not BANNED.search(lines[0].split(": ", 1)[0])


def test_a_finding_filtered_below_its_severity_and_still_open_is_named_as_a_note(tmp_path):
    vague = "The shutdown handler logs a vague message when the service stops."
    _filtered(tmp_path, "major", "minor", vague)
    state = {"sprint_attempts": [_attempt(_open("minor", vague), _open("minor", "A name could be clearer."))]}

    lines = open_findings_at_release.at_release(state, tmp_path)

    assert len(lines) == 1 and "[major], recorded minor" in lines[0] and "vague message" in lines[0]
    blocking, notes = completion_verdict.split(lines)
    assert (blocking, notes) == ([], lines)


def test_a_destroying_finding_no_reviewer_ever_gated_is_named_as_a_note(tmp_path):
    state = {"sprint_attempts": [_attempt(_open("medium", WIPES_ON_A_VISIT, source="security"))]}

    lines = open_findings_at_release.at_release(state, tmp_path)

    assert len(lines) == 1 and "[medium]" in lines[0] and "security review" in lines[0]
    assert completion_verdict.verdict(lines) == completion_verdict.DELIVERED


def test_a_gating_finding_the_sprint_was_accepted_past_is_named_as_a_note(tmp_path):
    open_major = {**_open("major", "Title and body are validated in two places with different rules."), "gating": True,
                  "disposition": "open"}
    state = {"sprint_attempts": [_attempt(open_major)]}

    lines = open_findings_at_release.at_release(state, tmp_path)

    assert len(lines) == 1 and "[major]" in lines[0] and "two places" in lines[0]
    # Not blocking, but a known defect, never plain "delivered" (LF.2153).
    assert completion_verdict.verdict(lines) == completion_verdict.DELIVERED_WITH_KNOWN_DEFECTS


def test_adopted_advice_still_open_is_left_to_its_own_release_line(tmp_path):
    """Adopted specialist advice not built already reaches the release by its own line; named twice it is noise."""
    advice = {**_open("major", "[database specialist] 1 adopted item(s) due and not built: DB-6: one index per lookup.",
                      source="advice"), "gating": True, "disposition": "open"}

    assert open_findings_at_release.at_release({"sprint_attempts": [_attempt(advice)]}, tmp_path) == []


def test_a_finding_fixed_in_a_revision_or_from_an_earlier_sprint_is_not_named(tmp_path):
    _filtered(tmp_path, "blocking", "minor", WIPES_ON_A_VISIT)
    fixed = {**_open("blocking", WIPES_ON_A_VISIT), "disposition": "fixed in a revision"}
    earlier = {**_attempt(_open("minor", WIPES_ON_A_VISIT)), "sprint_index": 0}
    state = {"sprint_attempts": [earlier, {**_attempt(fixed), "sprint_index": 1}]}

    assert open_findings_at_release.at_release(state, tmp_path) == []
