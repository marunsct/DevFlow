"""204 of 229 stage summaries on disk held a heading and nothing else.

`_outcome_summary` returns "" for a stage whose schema has neither a status nor findings - right for the live
activity stream, which keeps its silence. The same empty string was written to `docs/stage_summaries/<stage>.md`:
every specialist, defect fix and test round left 25 bytes, a heading; only the three reviewing stages said anything.
The document now gets what the stage returned, and an answer that carries nothing writes no document at all.
"""

from __future__ import annotations

import pytest

from app.agents.specialists import SpecialistOutput, VerificationRun
from app.graph.workflow import (
    MOST_ITEMS_IN_A_STAGE_SUMMARY,
    _outcome_summary,
    _what_this_stage_reported,
)


def _the_summary_a_stage_leaves(root, stage_name: str, answer) -> str | None:
    """What the stage runner writes to `docs/stage_summaries/<stage>.md` for a stage answering `answer`, or None."""
    from types import SimpleNamespace

    from app.graph import workflow

    class _Answering:
        def invoke(self, request, config=None):
            return {"structured_response": answer, "messages": []}

    workflow._run_gated_agent(
        {"stage": stage_name, "repository": SimpleNamespace(root_path=str(root))},
        {"configurable": {"thread_id": "thread-outer"}},
        stage_name=stage_name, agent=_Answering(),
        initial_request={"messages": [{"role": "user", "content": "Do the work."}]},
        output_key="answer", next_stage="next",
    )
    path = root / "docs" / "stage_summaries" / f"{stage_name}.md"
    return path.read_text(encoding="utf-8") if path.exists() else None


class _Bare:
    pass


@pytest.mark.parametrize("answer, said", [
    (SpecialistOutput(changed_files=["task-manager/app.js", "task-manager/index.html"]),
     ["Files changed (2):", "- task-manager/app.js"]),
    (SpecialistOutput(decisions=["Used focusout instead of blur"]), ["Decisions (1):", "focusout"]),
    (SpecialistOutput(tests=["something"]), ["Tests (1):"]),
    (SpecialistOutput(documentation=["something"]), ["Documentation (1):"]),
    (SpecialistOutput(risks=["something"]), ["Risks (1):"]),
    (SpecialistOutput(blockers=["something"]), ["Blockers (1):"]),
    (SpecialistOutput(verification=[VerificationRun(command="npm test", exit_code=0)]),
     ["Commands run (1):", "npm test"]),
])
def test_a_specialist_s_summary_records_what_it_returned(answer, said):
    body = _what_this_stage_reported(answer)

    for words in said:
        assert words in body


def test_a_long_list_is_capped_and_counted_and_what_changed_comes_first():
    many = [f"file{index}.js" for index in range(MOST_ITEMS_IN_A_STAGE_SUMMARY + 4)]

    body = _what_this_stage_reported(SpecialistOutput(changed_files=many, decisions=["d"], blockers=["b"]))

    assert f"Files changed ({len(many)}):" in body and "and 4 more" in body
    assert body.index("Files changed") < body.index("Decisions") < body.index("Blockers")


@pytest.mark.parametrize("answer", [SpecialistOutput(), SpecialistOutput(decisions=["", "   "]), _Bare()])
def test_an_answer_that_carries_nothing_produces_no_body(answer):
    assert _what_this_stage_reported(answer) == ""


def test_the_document_is_skipped_rather_than_written_empty(tmp_path):
    """A file that exists and says nothing is worse than no file."""
    assert _the_summary_a_stage_leaves(tmp_path, "specialist_backend_0", SpecialistOutput()) is None

    written = _the_summary_a_stage_leaves(tmp_path, "specialist_backend_1", SpecialistOutput(decisions=["Kept the list sorted"]))
    assert "- Kept the list sorted" in written


class TestTheStreamIsUnchanged:
    def test_a_specialist_still_publishes_nothing(self):
        """Its silence is a decision `_outcome_summary` documents, and it stands."""
        assert _outcome_summary(SpecialistOutput(changed_files=["a.js"])) == ""

    def test_a_reviewing_stage_keeps_its_own_summary(self, tmp_path):
        """The verdict is the whole story for it, so the fallback must not replace it."""
        from app.agents.milestone_reviewer import MilestoneReviewOutput

        review = MilestoneReviewOutput.model_validate({
            "status": "changes_required", "acceptance_evidence": "read", "documentation_reviewed": True,
            "tests_reviewed": True, "findings": [{"category": "testing", "severity": "major",
                                                  "description": "The count is wrong", "required_remediation": "r",
                                                  "affected_files": []}],
        })

        written = _the_summary_a_stage_leaves(tmp_path, "milestone_review", review)

        assert "Outcome: changes_required" in written and "The count is wrong" in written
