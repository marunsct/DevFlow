"""A whole run, from the brief to its end, through the real compiled graph on a scripted model (plan item 10).

Measured in the deep review of 2026-12-22: 19,594 tests, and none ran the graph from intake to release. Each node was
tested alone, so a route between nodes - a stage handing on to the wrong next stage, a fix loop that never returns
to the test round, an escalation that is never reached - was first seen in a live run hours long. These three runs
go through every stage of a small Python library with the model scripted at its edge (`a_scripted_run`) and the
product's own tests run for real: a clean run that releases, a defect found and fixed on the way, and a sprint its
fixers cannot finish that is put to a person.
"""
from __future__ import annotations

import json
import subprocess
import sys

from a_scripted_run import drive, dump
from whole_run_replies import BRIEF, PROJECT, with_a_bug, wordcount_script


def in_order(path: list[str], stages: list[str]) -> bool:
    """Whether `stages` appear in `path` in this order, other stages between them allowed."""
    walked = iter(path)
    return all(stage in walked for stage in stages)


def the_locked_suite_passes(root) -> bool:
    """Whether the product as delivered passes its locked acceptance suite, run here as a person would run it."""
    done = subprocess.run([sys.executable, "-m", "pytest", "acceptance", "-q", "-p", "no:cacheprovider"],
                          cwd=root / PROJECT, capture_output=True, text=True, timeout=120)
    return done.returncode == 0


def the_decisions(root) -> list[dict]:
    return json.loads((root / ".harness" / "decisions.json").read_text())


def test_a_clean_run_goes_from_the_brief_through_every_stage_to_a_release(tmp_path, monkeypatch):
    root = tmp_path / "work"
    root.mkdir()

    run = drive(wordcount_script(), root, BRIEF, monkeypatch)

    assert run.state["stage"] == "complete" and not run.state.get("error"), dump(run)
    assert in_order(run.path, [
        "product_manager", "stack_selector", "principal_architect", "architecture_review", "scaffold",
        "scrum_master", "acceptance_author", "acceptance_review", "technical_lead", "specialist_dispatch", "ci_gate",
        "code_review", "test_and_triage", "milestone_review", "release", "complete",
    ]), dump(run)
    assert "defect_remediation" not in run.path and "escalation" not in run.path, dump(run)
    assert [d["decision"] for d in the_decisions(root) if d["point"] == "release"] == ["release"]
    assert the_locked_suite_passes(root)


def test_a_defect_the_test_round_finds_is_fixed_and_the_run_still_releases(tmp_path, monkeypatch):
    root = tmp_path / "work"
    root.mkdir()

    run = drive(wordcount_script(**with_a_bug()), root, BRIEF, monkeypatch)

    assert run.state["stage"] == "complete" and not run.state.get("error"), dump(run)
    assert in_order(run.path, ["test_and_triage", "defect_remediation", "test_and_triage", "milestone_review",
                               "release", "complete"]), dump(run)
    ledger = [(r["event"], r["defect_id"]) for r in run.transcript() if r.get("kind") == "defect"
              and r["event"] in ("raised", "fixed", "left open", "reverted")]
    raised = [key for event, key in ledger if event == "raised"]
    assert len(raised) == 1 and ledger[-1] == ("fixed", raised[0]), ledger
    assert the_locked_suite_passes(root)


def test_a_sprint_its_fixers_cannot_finish_is_escalated_to_a_person_with_what_still_fails(tmp_path, monkeypatch):
    root = tmp_path / "work"
    root.mkdir()
    stuck = [{"blockers": ["The cause is not in wordcount/core.py as far as I can tell; nothing was changed."]}]

    run = drive(wordcount_script(**with_a_bug(defect_fix=stuck)), root, BRIEF, monkeypatch,
                a_person_decides=("escalation",))

    assert run.state["stage"] == "awaiting_user_review:escalation", dump(run)
    assert in_order(run.path, ["test_and_triage", "defect_remediation", "test_and_triage", "escalation",
                               "user_review_escalation"]), dump(run)
    assert "release" not in run.path, dump(run)
    page = (root / "docs" / "reviews" / "escalation.md").read_text()
    still_failing = page.split("## Acceptance criteria still failing", 1)[1].split("##", 1)[0]
    assert "AC-2" in still_failing and "AC-1" not in still_failing and "AC-3" not in still_failing
    assert "Remediation attempts: 3/3" in page
