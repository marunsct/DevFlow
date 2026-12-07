"""A task whose whole deliverable is a document no agent may write is refused, and told where its content goes.

Measured on one run: the lead delegated "Update docs/sprint_plan.md to include a new section detailing the filtering
feature implementation." The note saying the tool refuses was in the brief; the documentation specialist wrote an
invented `docs/placeholder_for_sprint_plan_content.md` and another stage wrote it twice more, empty.

Measured across the stored transcripts: 25 documentation stages, 223 model calls, two writes between them. Every
task sampled opened "Update docs/technical_specification.md ...", "Update docs/milestone_review.md ..." or "Edit the
existing docs/architecture_review.md ...". The commoner shape slipped through because a criterion usually continues
the sentence rather than repeating the filename ("- contains a section titled 'Global Export' ...").
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.agents.technical_lead import SpecialistTask


def _task(description: str, criteria: list[str] | None = None) -> SpecialistTask:
    return SpecialistTask(specialist_role="documentation", task_description=description,
                          acceptance_criteria=criteria or [])


@pytest.mark.parametrize("description, criteria", [
    # The measured task.
    ("Update docs/sprint_plan.md to include a new section detailing the filtering feature implementation.",
     ["docs/sprint_plan.md contains updated content with filtering details"]),
    # A criterion that continues the sentence: the shape that let 223 model calls through.
    ("Update docs/milestone_review.md to reflect that the test suite passed",
     ["- docs/milestone_review.md contains a section titled 'Test Results'",
      "- contains a section titled 'Global Export' with relevant details."]),
    ("Edit the existing docs/architecture_review.md file to include chunking", ["- the section is present"]),
    ("Revise docs/sprint_plan.md with the filtering section", ["- the section is present"]),
    ("Rewrite docs/milestone_review.md to record the passing suite", ["- the section is present"]),
    # No criteria at all: nothing narrows it, so the document is the whole of it.
    ("Update docs/technical_specification.md with the new API", []),
])
def test_a_task_that_only_changes_a_workflow_document_is_refused_and_told_where_the_content_goes(description, criteria):
    with pytest.raises(ValidationError) as refused:
        _task(description, criteria)

    message = str(refused.value)
    assert "no agent can change" in message and "writes itself" in message
    # A prohibition with no alternative is what produced the invented file.
    assert "Delegate the real work instead" in message and "structured response" in message


@pytest.mark.parametrize("name", [
    "architecture_review.md", "milestone_plan.md", "milestone_review.md", "product_intake.md", "security_review.md",
    "sprint_plan.md", "technical_specification.md", "technology_stack.md", "tools_and_models.md",
])
def test_every_document_the_workflow_owns_is_covered(name):
    with pytest.raises(ValidationError):
        _task(f"Update docs/{name} with this milestone's outcome")


@pytest.mark.parametrize("description, criteria", [
    # Real work beside the document: the `and` boundary protects this common good case.
    ("Implement filtering and update docs/sprint_plan.md", ["- Filtering works for all, active and completed"]),
    ("Create app.js implementing CRUD operations against localStorage", ["- addTask adds a task with a unique id"]),
    ("Update README.md with setup instructions", ["- README explains setup"]),
    # `docs/README.md` is the project's, not the workflow's.
    ("Document the filter feature in docs/README.md", ["docs/README.md explains it"]),
])
def test_work_that_is_more_than_a_workflow_document_is_left_alone(description, criteria):
    assert _task(description, criteria).task_description == description
