"""A milestone revision assigns what the review asked for, not the whole plan again.

The technical lead revising a milestone plan is given the previous plan and
the review's new comments. One run's second revision kept the previous plan's
tasks - a stray CSS brace and a dead rule, both removed a revision earlier and
not mentioned by the review that sent it back - and added the new ones. The
specialist sent back to them found nothing to fix and spent its turns
re-reading `style.css` to be sure: fifteen refused reads and a 21,000-token reply.
"""

from __future__ import annotations

from app.agents.technical_lead import build_milestone_revision_request


def test_the_lead_is_told_the_previous_plan_is_done_and_only_a_requested_change_earns_work() -> None:
    request = build_milestone_revision_request(
        '{"delegated_tasks": [{"task_description": "Remove the stray brace in style.css"}]}',
        ["[major] saveTasks() never checks window.__storageUnavailable."],
    )
    prompt = " ".join(request["messages"][0]["content"].split())

    assert "The tasks in the plan above HAVE ALREADY BEEN CARRIED OUT" in prompt
    assert "Do not assign them again" in prompt
    assert "A task belongs in this revision only if one of the requested changes asks for it" in prompt
    assert "work the review does not mention is done" in prompt
    assert "saveTasks() never checks window.__storageUnavailable" in prompt
