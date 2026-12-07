"""A reply cut off at the output ceiling before it wrote anything is named as such, and the stage is not restarted.

One run failed after 3 hours 23 minutes at `defect_fix_2_4`: fourteen replies came back with `finish_reason: length`,
no text and no tool call, and the operator was offered four guesses ("Common causes, in the order worth checking")
while the flag on the message said which was right. The message now reads the flag, names the settings that fix it,
and says a fresh conversation cannot help, because the ceiling is per reply.

The restart was left in after the message was fixed, and one run reproduced it: `test_round_2`, after four sprints
of work, was restarted three times on fresh conversations, hit the same ceiling each time, and failed an hour after
it could have. A reply cut off *after* it wrote something is still retried: a second pass may fit.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from app.graph.workflow import (
    StageGaveNoAnswer,
    _it_spent_its_whole_output_budget,
    _missing_structured_response,
    _nothing_but_reasoning,
    _run_gated_agent,
    _the_reply_was_cut_off_before_it_began,
)


class _Reply:
    """An AI message as a provider hands it back."""

    type = "ai"

    def __init__(self, content: str = "", finish: str = "stop", where: str = "response_metadata",
                 tool_calls: tuple[Any, ...] = ()) -> None:
        self.content = content
        self.tool_calls = list(tool_calls)
        setattr(self, where, {"finish_reason": finish})


@pytest.mark.parametrize("reply, cut_off, nothing_but_reasoning", [
    (_Reply(finish="length"), True, True),
    (_Reply(finish="length", where="additional_kwargs"), True, True),
    (_Reply(finish="length", content="   \n "), True, True),
    (_Reply(finish="length", content="Here is the analysis so far..."), True, False),
    (_Reply(finish="length", tool_calls=({"name": "read_file", "id": "c1"},)), True, False),
    (_Reply("some text", "stop"), False, False),
    (_Reply(finish="tool_calls"), False, False),
    (_Reply(finish="content_filter"), False, False),
    (_Reply(finish=""), False, False),
    (SimpleNamespace(type="ai", content=""), False, False),
], ids=["truncated-empty", "flag-in-additional-kwargs", "whitespace-only", "truncated-after-writing",
        "truncated-after-a-call", "stop", "tool-calls", "content-filter", "no-reason", "no-metadata"])
def test_a_reply_cut_off_before_it_began_is_told_from_every_other_ending(reply, cut_off, nothing_but_reasoning):
    assert _the_reply_was_cut_off_before_it_began(reply) is cut_off
    assert _nothing_but_reasoning(reply) is nothing_but_reasoning


def test_a_missing_message_is_not_a_reply_spent_on_reasoning():
    assert _nothing_but_reasoning(None) is False


class _CutOffAgent:
    """A role agent whose every reply ends at the ceiling with `content`."""

    workflow_response_format = None

    def __init__(self, content: str) -> None:
        self.content = content

    def invoke(self, request, config=None):  # noqa: ARG002
        return {"messages": [_Reply(self.content, finish="length")], "structured_response": None}

    def get_state(self, config):  # noqa: ARG002
        return SimpleNamespace(values={"messages": []}, next=())


def _run(tmp_path, content: str):
    return _run_gated_agent(
        {"stage": "milestone_review", "repository": SimpleNamespace(root_path=str(tmp_path))},
        {"configurable": {"thread_id": "outer"}},
        stage_name="milestone_review", agent=_CutOffAgent(content),
        initial_request={"messages": [{"role": "user", "content": "review"}]},
        output_key="out", next_stage="release",
    )


def test_a_stage_whose_reply_spent_its_whole_budget_fails_at_once_naming_the_remedy(tmp_path, monkeypatch):
    monkeypatch.setenv("MODEL_MAX_OUTPUT_TOKENS", "20000")

    with pytest.raises(StageGaveNoAnswer) as failed:
        _run(tmp_path, "")

    message = str(failed.value)
    assert "FRESH CONVERSATION CANNOT FIX THIS" in message
    assert "20000 output tokens" in message and "thinking_effort" in message
    assert "attempt" not in message, "nothing was retried"


def test_a_stage_whose_reply_was_cut_off_after_writing_is_restarted(tmp_path):
    update = _run(tmp_path, "Here is the analysis so far...")

    assert update["structured_retries"]["milestone_review"] == 1


def test_the_failure_names_the_cause_rather_than_four_guesses():
    message = _missing_structured_response("defect_fix_2_4", {"messages": [_Reply(finish="length")]}, attempts=3)

    assert "spent its entire output budget" in message
    assert "finish_reason: length" in message
    assert "Common causes" not in message


def test_the_budget_message_says_why_a_restart_cannot_help_and_never_that_every_attempt_hit_the_ceiling():
    """On one run the attempt before the last ended on its model-call budget, and the message said "hit the same
    ceiling each time" anyway."""
    message = _it_spent_its_whole_output_budget("defect_fix_2_4", 3)

    assert "per reply, not" in message
    assert "attempt 3 at the stage" in message
    assert "each time" not in message


def test_the_budget_message_stays_readable_when_the_budget_is_unset(monkeypatch):
    monkeypatch.delenv("MODEL_MAX_OUTPUT_TOKENS", raising=False)

    message = _it_spent_its_whole_output_budget("a_stage", 1)

    assert "its configured output limit" in message and "MODEL_MAX_OUTPUT_TOKENS" in message
    assert "None" not in message


@pytest.mark.parametrize("content, says, never", [
    ("Here is my structured response: ...", ["wrote the answer as prose"], "output budget"),
    ("", ["no final message at all", "Common causes"], "output budget"),
], ids=["prose", "empty-stop"])
def test_a_reply_that_ended_cleanly_without_an_answer_gets_the_other_diagnosis(content, says, never):
    message = _missing_structured_response("a_stage", {"messages": [_Reply(content, "stop")]})

    assert all(said in message for said in says) and never not in message
