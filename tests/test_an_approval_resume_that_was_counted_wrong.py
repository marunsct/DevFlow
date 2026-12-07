"""A miscounted resume must not end a run that has done all its work.

`decisions_for` counts the actions the paused checkpoint records;
`HumanInTheLoopMiddleware` counts the tool calls still hanging when the resume
arrives. One run ended because those two disagreed inside a parallel worker:

    ValueError: Number of human decisions (2) does not match number of hanging
    tool calls (1).
    During task with name 'HumanInTheLoopMiddleware.after_model'
    During task with name 'specialist_worker'

It is rare and it is not new - one run ended the same way on 2026-09-11,
before any of this session's changes - and why the counts differ is not
established. So this recovers rather than claiming a cure: answer the number the
middleware says it is holding. The alternative is losing every stage that came
before over bookkeeping, and one run had four sprints of work behind it.

Only for `approve` and `reject`. They carry no per-action payload and mean the
same thing however many calls they answer. An `edit` names one specific
replacement, and `decisions_for` records what happened the last time somebody
replicated one to clear this crash: the wrong content is written to every other
call. That one re-raises.
"""

from __future__ import annotations

from typing import Any

import pytest

from app.agents.approval import resume_with_decision

class _Agent:
    """An agent that refuses the first resume the way LangGraph does."""

    def __init__(self, *, actions: int, hanging: int) -> None:
        self._actions = actions
        self._hanging = hanging
        self.attempts: list[int] = []

    def get_state(self, _config: dict) -> Any:
        class Interrupt:
            value = {"action_requests": [{} for _ in range(self._actions)]}

        class Snapshot:
            interrupts = (Interrupt(),)

        return Snapshot()

    def invoke(self, command: Any, config: dict) -> dict:  # noqa: ARG002
        sent = len(command.resume["decisions"])
        self.attempts.append(sent)
        if sent != self._hanging:
            raise ValueError(
                f"Number of human decisions ({sent}) does not match number of "
                f"hanging tool calls ({self._hanging})."
            )
        return {"ok": sent}


class TestTheResumeRecovers:
    @pytest.mark.parametrize("decision, actions", [("approve", 2), ("reject", 3)])
    def test_an_approve_or_reject_is_retried_with_the_count_it_wants(self, decision: str, actions: int) -> None:
        agent = _Agent(actions=actions, hanging=1)

        assert resume_with_decision(agent, "t:specialist_backend_0:ab", {"type": decision}) == {"ok": 1}
        assert agent.attempts == [actions, 1], "first the counted number, then the real one"

    def test_an_edit_is_never_replicated(self) -> None:
        """The failure mode `decisions_for` documents: six wrong writes."""
        agent = _Agent(actions=1, hanging=2)

        with pytest.raises(ValueError, match="hanging tool calls"):
            resume_with_decision(agent, "t:x:1", {"type": "edit", "args": {"a": 1}})

        assert agent.attempts == [1], "no retry was attempted"

    def test_a_resume_that_was_counted_right_is_one_call(self) -> None:
        """The ordinary path must not gain a retry."""
        agent = _Agent(actions=2, hanging=2)

        assert resume_with_decision(agent, "t:x:1", {"type": "approve"}) == {"ok": 2}
        assert agent.attempts == [2]

    @pytest.mark.parametrize("message", [
        pytest.param("the checkpointer is unreachable", id="an unrelated error"),
        pytest.param("Number of human decisions (3) does not match number of hanging tool calls (1).",
                     id="a count that does not describe the call just made"),
        pytest.param("Number of human decisions (1) does not match number of hanging tool calls (1).",
                     id="the count it was sent"),
        pytest.param("Number of human decisions (1) does not match number of hanging tool calls (0).",
                     id="no call hanging"),
    ])
    def test_a_refusal_naming_no_count_to_answer_still_raises(self, message: str) -> None:
        class Broken(_Agent):
            def invoke(self, command: Any, config: dict) -> dict:  # noqa: ARG002
                self.attempts.append(len(command.resume["decisions"]))
                raise ValueError(message)

        agent = Broken(actions=1, hanging=1)

        with pytest.raises(ValueError, match=message[:20]):
            resume_with_decision(agent, "t:x:1", {"type": "approve"})
        assert agent.attempts == [1]

    def test_the_retry_is_not_retried(self) -> None:
        """One recovery, not a loop: a second refusal propagates.

        This agent moves the goalposts - it asks for a different count each time -
        so the retry is refused as well and must be allowed to fail.
        """

        class NeverSatisfied(_Agent):
            def invoke(self, command: Any, config: dict) -> dict:  # noqa: ARG002
                sent = len(command.resume["decisions"])
                self.attempts.append(sent)
                raise ValueError(
                    f"Number of human decisions ({sent}) does not match number "
                    f"of hanging tool calls ({sent + 1})."
                )

        agent = NeverSatisfied(actions=2, hanging=99)

        with pytest.raises(ValueError, match="hanging tool calls"):
            resume_with_decision(agent, "t:x:1", {"type": "approve"})

        assert agent.attempts == [2, 3], "one retry, then the failure stands"
