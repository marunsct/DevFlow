"""Ending a stage that has answered and started going in a circle.

Measured on one run: `milestone_review` emitted its complete verdict as
message content alongside a `read_file` call twenty-seven times, asking for the
same twenty lines of the same file every time, until the recursion limit
stopped it. See `app.agents.settled_answer` for the whole account.
"""

from __future__ import annotations

import json
import logging
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from pydantic import BaseModel, Field, ValidationError

from app.agents import settled_answer
from app.agents.settled_answer import (
    MODEL_CALLS_PER_STAGE,
    _answer_in,
    _asks_only_for_what_cannot_have_changed,
    _call_signature,
    _repair_json,
    _running_out_of_room,
    _why_it_was_not_accepted,
    build_settled_answer_middleware,
    failing_fields,
)
from app.agents.specialists import SpecialistOutput


class Verdict(BaseModel):
    status: str
    reason: str


ANSWER = '{"status": "changes_required", "reason": "tests copy the code"}'


def _ai(content: str, calls: list[dict] | None = None) -> AIMessage:
    return AIMessage(content=content, tool_calls=calls or [], id="last")


def _call(name: str, args: dict, id_: str = "c1") -> dict:
    return {"name": name, "args": args, "id": id_, "type": "tool_call"}


def _after(state: dict, schema=Verdict):
    return build_settled_answer_middleware(schema, "milestone_review").after_model(state, None)


def _ended(update) -> bool:
    return update is not None and update["jump_to"] == "end"


def _turns(count: int) -> list[AIMessage]:
    return [AIMessage(content=f"step {i}", id=f"m{i}") for i in range(count)]


class _Request:
    """A model request: what the middleware may override before the call."""

    def __init__(self, messages, response_format=None):
        self.messages = messages
        self.response_format = response_format

    def override(self, **changes):
        return _Request(changes.get("messages", self.messages), self.response_format)


def _sent(middleware, request) -> list:
    """The messages the model is actually sent after the middleware has had its say."""
    captured = {}

    def handler(final):
        captured["messages"] = final.messages
        return SimpleNamespace(result=[])

    middleware.wrap_model_call(request, handler)
    return captured["messages"]


# --- the one run shape -----------------------------------------------


def test_an_answered_stage_repeating_a_read_is_ended() -> None:
    repeated = _call("read_file", {"file_path": "/a/script.test.mjs", "limit": 20, "offset": 20})
    state = {
        "messages": [
            HumanMessage(content="review the milestone"),
            AIMessage(content="looking", tool_calls=[dict(repeated, id="c0")], id="first"),
            ToolMessage(content="lines 21-40", tool_call_id="c0"),
            _ai(ANSWER, [repeated]),
        ]
    }

    update = _after(state)

    assert _ended(update)
    settled = update["messages"][0]
    # The pending call is dropped, or the thread ends holding a call with no
    # result - invalid history for the nudge, which re-invokes this thread.
    assert not settled.tool_calls
    # The answer stays where the normal return path already looks for it.
    assert settled.content == ANSWER
    assert settled.id == "last"


@pytest.mark.parametrize(("content", "pending"), [
    # The safety property: an answer plus a NEW request is progress. Without this the middleware would stop a model
    # the first time it wrote a provisional verdict, a worse failure than the spin it fixes.
    (ANSWER, "/a/index.html"),
    # Re-reading a file is ordinary. Only an answer makes stopping safe.
    ("let me check that again", "/a/script.js"),
    # `{"status": "ok"}` is missing `reason`, so it does not satisfy the schema.
    ('I will return {"status": "ok"} once I have checked', "/a/script.js"),
])
def test_a_stage_without_both_an_answer_and_a_repeat_is_left_alone(content, pending) -> None:
    state = {
        "messages": [
            AIMessage(content="looking", tool_calls=[_call("read_file", {"file_path": "/a/script.js"}, "c0")],
                      id="first"),
            ToolMessage(content="...", tool_call_id="c0"),
            _ai(content, [_call("read_file", {"file_path": pending})]),
        ]
    }

    assert _after(state) is None


def test_a_stage_under_its_budget_with_no_answer_is_left_alone() -> None:
    """The safety property for the new stop: a budget is not a deadline.

    A stage that has not answered and has not spent its budget is still
    working, and stopping it would cut short every slow-but-healthy stage.
    """
    repeated = _call("run_terminal_command", {"command": "npm test"})
    messages = [
        AIMessage(content="looking", tool_calls=[dict(repeated, id="c0")], id="first"),
        ToolMessage(content="tests failed", tool_call_id="c0"),
    ]
    messages += [_ai("running the tests again", [repeated]) for _ in range(10)]

    middleware = build_settled_answer_middleware(Verdict, "s", 40)
    assert middleware.after_model({"messages": messages}, None) is None


@pytest.mark.parametrize("content", [
    ANSWER,
    # The shape one run actually emitted: the answer under a `SpecialistOutput` key.
    '{"SpecialistOutput": {"status": "changes_required", "reason": "t"}}',
    # Prose with a fenced ```json block instead of bare JSON.
    "Here is my verdict:\n\n```json\n" + ANSWER + "\n```\n",
])
def test_an_answer_returned_as_a_message_with_no_tool_call_ends_the_stage(content) -> None:
    """One run's `specialist_testing_1` emitted its complete, valid
    response as a message and stopped calling tools - twenty times in a row.

    The answer was already there. This middleware returned None at a guard that
    assumed a turn with no pending call needs no decision, so nothing ended the
    stage and the model was asked again for something it had already given.
    """
    update = _after({"messages": [_ai(content)]})

    assert _ended(update)
    assert not update["messages"][0].tool_calls


@pytest.mark.parametrize("messages", [
    # Prose with no answer in it is the model thinking out loud or asking a question.
    [_ai("I will check the tests next")],
    # A schema failure is not an answer: the model is sent the validation errors and given another turn.
    [_ai('{"status": "changes_required"}')],
    [],
    [HumanMessage(content="hello")],
])
def test_a_turn_with_no_valid_answer_and_no_pending_call_is_left_alone(messages) -> None:
    assert _after({"messages": messages}) is None


def test_a_stage_with_no_schema_has_nothing_to_be_finished_with() -> None:
    repeated = _call("read_file", {"file_path": "/a/script.js"})
    state = {
        "messages": [
            AIMessage(content="looking", tool_calls=[dict(repeated, id="c0")], id="first"),
            ToolMessage(content="...", tool_call_id="c0"),
            _ai(ANSWER, [repeated]),
        ]
    }

    assert _after(state, schema=None) is None


# --- the parts ------------------------------------------------------------


def test_identical_arguments_in_a_different_order_are_the_same_request() -> None:
    """Argument dicts are not ordered, and a spin must not hide behind that."""
    a = _call("read_file", {"file_path": "/a.js", "limit": 20})
    b = _call("read_file", {"limit": 20, "file_path": "/a.js"})

    assert _call_signature(a) == _call_signature(b)


def test_one_new_call_among_repeats_counts_as_progress() -> None:
    seen = AIMessage(content="", tool_calls=[_call("read_file", {"p": 1}, "c0")], id="a")
    pending = [_call("read_file", {"p": 1}, "c1"), _call("read_file", {"p": 2}, "c2")]

    assert not _asks_only_for_what_cannot_have_changed(pending, [seen])


# --- the graph has to honour the jump -------------------------------------


def _always_the_same_model(ran: list[str]):
    """A model that writes the finished verdict and asks for the same bytes again, as the measured run did."""
    from langchain_core.language_models import BaseChatModel
    from langchain_core.outputs import ChatGeneration, ChatResult

    class AlwaysTheSame(BaseChatModel):
        @property
        def _llm_type(self) -> str:
            return "always-the-same"

        def bind_tools(self, tools, **kwargs):  # noqa: ANN001, ARG002
            return self

        def with_structured_output(self, schema, **kwargs):  # noqa: ANN001, ARG002
            return self

        def _generate(self, messages, stop=None, run_manager=None, **kwargs):  # noqa: ANN001
            message = AIMessage(content=ANSWER, tool_calls=[_call("peek", {"path": "/a/script.test.mjs"}, f"c{len(ran)}")])
            return ChatResult(generations=[ChatGeneration(message=message)])

    return AlwaysTheSame()


def _plain_agent(model, tools, middleware):
    from langchain.agents import create_agent

    return create_agent(model=model, tools=tools, middleware=middleware)


def _deep_agent(model, tools, middleware):
    from deepagents import create_deep_agent

    return create_deep_agent(model=model, tools=tools, system_prompt="review the milestone", response_format=Verdict,
                             middleware=middleware)


@pytest.mark.parametrize("build", [_plain_agent, _deep_agent])
def test_the_agent_graph_actually_stops(build) -> None:
    """The hook returning `jump_to` proves nothing on its own.

    `can_jump_to` has to reach the compiled graph as a conditional edge, or the
    update is accepted and the loop carries on exactly as it did on one run. The real
    path builds agents with `create_deep_agent`, which composes its own middleware
    around the caller's, so both builders are driven with a model that reproduces
    that run - verdict as content, plus the same call every time.
    """
    from langchain_core.tools import tool

    ran: list[str] = []

    @tool
    def peek(path: str) -> str:
        """Read a path."""
        ran.append(path)
        return "the same twenty lines every time"

    agent = build(_always_the_same_model(ran), [peek], [build_settled_answer_middleware(Verdict, "milestone_review")])

    result = agent.invoke({"messages": [HumanMessage(content="review it")]}, {"recursion_limit": 25})

    # Turn one makes the call for the first time - nothing repeated yet, so it
    # is left alone. Turn two repeats it with the answer already written, and
    # is stopped. Without the middleware this runs to the recursion limit.
    assert ran == ["/a/script.test.mjs"], f"expected one tool run, got {ran}"
    assert not getattr(result["messages"][-1], "tool_calls", None)


# --- what happened between two identical requests ---------------------------


_WRITE = _call("write_artifact", {"relative_path": "a/script.js"}, "c1")


@pytest.mark.parametrize(("between", "results", "ended"), [
    # A specialist that writes a file and reads it back issues a byte-identical request and gets different content.
    # Counting that as a repeat would cut a working stage off mid-way: the false positive worse than the spin.
    (_WRITE, ['{"status": "written", "lines": 40}'], False),
    # `"status": "unchanged"` means the file already held this content.
    (_WRITE, ['{"status": "unchanged", "path": "a/script.js"}'], True),
    # `npm install` can fail after writing a lockfile and half a tree; only the write tools promise a refusal wrote
    # nothing.
    (_call("run_terminal_command", {"command": ["npm", "install"]}, "c1"), ['{"error": "exit 1", "stderr": "ERESOLVE"}'],
     False),
    # A write whose result is missing: unknown means "assume it did something" - the cheaper mistake.
    (_WRITE, [], False),
])
def test_a_repeat_is_a_circle_only_when_nothing_changed_between(between, results, ended) -> None:
    read = _call("read_file", {"file_path": "/a/script.js"})
    messages = [
        AIMessage(content="", tool_calls=[dict(read, id="c0")], id="m0"),
        ToolMessage(content="old contents", tool_call_id="c0"),
        AIMessage(content="", tool_calls=[between], id="m1"),
        *[ToolMessage(content=result, tool_call_id="c1") for result in results],
        _ai(ANSWER, [read]),
    ]

    assert _ended(_after({"messages": messages})) is ended


def test_a_repeat_after_the_write_is_still_a_circle() -> None:
    """The write only clears what came before it."""
    read = _call("read_file", {"file_path": "/a/script.js"})
    state = {
        "messages": [
            AIMessage(content="", tool_calls=[_call("write_artifact", {"relative_path": "a/script.js"}, "c0")],
                      id="m0"),
            ToolMessage(content="written", tool_call_id="c0"),
            AIMessage(content="", tool_calls=[dict(read, id="c1")], id="m1"),
            ToolMessage(content="new contents", tool_call_id="c1"),
            _ai(ANSWER, [read]),
        ]
    }

    assert _ended(_after(state))


REFUSED = (
    '{"error": "Refusing to write \'final_response.json\': this content is your '
    "structured response, not an artifact. It reaches the workflow through the "
    "response schema, which is the only way it is read - a copy on disk is read "
    "by nothing and changes nothing. Nothing was written. Return your structured "
    'response now instead."}'
)


def test_a_refused_write_repeated_is_a_circle() -> None:
    """The shape that killed three runs.

    The model writes a complete, valid answer as message content and, in the
    same turn, tries to save that answer to a file. The tool refuses - a
    structured response reaches the workflow through the schema and a copy on
    disk is read by nothing - so the filesystem does not move, and the model
    does the identical thing again. Counting the refusal as a change wiped the
    record of what had already been asked, so the repeat never looked like one.
    """
    write = _call("write_artifact", {"relative_path": "final_response.json"})
    state = {
        "messages": [
            AIMessage(content=ANSWER, tool_calls=[dict(write, id="c0")], id="m0"),
            ToolMessage(content=REFUSED, tool_call_id="c0"),
            _ai(ANSWER, [write]),
        ]
    }

    assert _ended(_after(state))


def test_a_failure_inside_the_check_leaves_the_loop_alone() -> None:
    """It runs after every model call of every gated stage.

    An exception here would end the stage, which is a worse failure than the
    spin this exists to prevent. A schema that raises on validation stands in
    for anything unexpected in the state.
    """

    class Exploding:
        @staticmethod
        def model_validate(payload):  # noqa: ANN001, ANN205
            raise RuntimeError("boom")

    repeated = _call("read_file", {"file_path": "/a/script.js"})
    state = {
        "messages": [
            AIMessage(content="", tool_calls=[dict(repeated, id="c0")], id="m0"),
            ToolMessage(content="...", tool_call_id="c0"),
            _ai(ANSWER, [repeated]),
        ]
    }

    assert _after(state, schema=Exploding) is None


# --- an answer that is nearly right --------------------------------------


def test_a_near_miss_is_told_which_fields_are_wrong() -> None:
    """The twenty-one minutes that prompted this.

    One run's `principal_architect` spent 21 minutes and fifteen answers
    emitting `"product_scope": {"covers": [...], "defers": [...]}` against a
    schema declaring `product_scope: str`. Pydantic says exactly what is wrong.
    The model never saw it: an answer written into the conversation goes
    through no validation at all, and only the structured-output channel
    validates.
    """
    why = _why_it_was_not_accepted(AIMessage(content='{"status": {"covers": ["a"]}, "reason": "r"}', id="m"), Verdict)

    assert "not a valid response for this stage" in why
    assert "status" in why
    assert "valid string" in why
    # It must forbid the two things a model does next: start over, or explain.
    assert "Do not start the work over" in why


@pytest.mark.parametrize("content", [
    ANSWER,
    # A model narrating its work has not attempted an answer; being told its prose is not JSON would interrupt it.
    "Let me look.",
    "",
])
def test_a_valid_answer_or_plain_prose_gets_no_correction(content) -> None:
    assert _why_it_was_not_accepted(AIMessage(content=content, id="m"), Verdict) == ""


def test_a_markdown_answer_is_corrected_on_its_shape() -> None:
    """One run's `specialist_testing_1` wrote its answer as Markdown to
    `docs/structured_response.md` twenty times. The write is refused for a
    reason that never mentions the answer's shape, so the model had nothing to
    correct and wrote the document again.
    """
    markdown = "---\n## Structured Response\n\n## changed_files - `todo-app/app.js`\n"
    why = _why_it_was_not_accepted(AIMessage(content=markdown, id="m"), Verdict)

    assert "Markdown document" in why
    assert "RETURNED" in why
    assert "JSON object" in why
    # The content was fine; only its shape was wrong.
    assert "the work is done, only its shape is wrong" in why


def test_a_fenced_code_block_is_corrected_too() -> None:
    """The same answer wrapped in a fence is still not returned, and the correction must say so."""
    fenced = "Here it is:\n\n```\nstatus = changes_required\n```\n"

    assert "JSON object" in _why_it_was_not_accepted(AIMessage(content=fenced, id="m"), Verdict)


def test_the_correction_reaches_the_request_without_touching_history() -> None:
    """Appending to history after an assistant message with pending tool calls
    would break their pairing, which is why this rides on the request."""
    request = _Request([HumanMessage(content="do it"), AIMessage(content='{"status": {"covers": []}, "reason": "r"}',
                                                                  id="m")])
    before = list(request.messages)

    sent = _sent(build_settled_answer_middleware(Verdict, "principal_architect"), request)

    assert request.messages == before
    assert "not a valid response" in str(sent[-1])


def test_the_real_shape_from_a_run_is_diagnosed() -> None:
    """The exact payload, against the exact schema."""
    from app.agents.principal_architect import TechnicalSpecificationOutput

    emitted = AIMessage(
        content=('{"product_scope": {"covers": ["A responsive single-page web application."], '
                 '"defers": ["Multi-user sync."]}, "component_boundaries": []}'),
        id="m",
    )

    why = _why_it_was_not_accepted(emitted, TechnicalSpecificationOutput)

    assert "product_scope" in why
    assert "valid string" in why


def test_the_failing_field_names_are_available_for_the_log() -> None:
    """Diagnosing what you cannot see is finding 47 again.

    On one run the log said `principal_architect` "sent an answer that
    does not satisfy its schema" four times and nothing about which part.
    """

    class Spec(BaseModel):
        product_scope: str
        component_boundaries: list[str]

    _why_it_was_not_accepted(
        AIMessage(content='{"product_scope": "fine", "component_boundaries": "not a list"}', id="m"), Spec)

    assert settled_answer._LAST_FAILING_FIELDS == ["component_boundaries"]
    assert settled_answer._LAST_FAILURE_KIND == "schema"


def test_failing_fields_reads_a_pydantic_error_and_survives_any_other() -> None:
    class Spec(BaseModel):
        a: str
        b: int

    with pytest.raises(ValidationError) as raised:
        Spec.model_validate({"a": [], "b": "x"})

    assert failing_fields(raised.value) == ["a", "b"]
    assert failing_fields(RuntimeError("boom")) == []


def test_an_answer_written_several_turns_ago_still_counts() -> None:
    """One run's `scrum_master` wrote a valid sprint plan at 15:23:30 and
    then spent eleven and a half minutes writing prose about creating files it
    has no tools to create. By the time it was circling, the last message held
    no answer, and reading only the last message made this check blind to it.
    """
    repeated = _call("glob", {"pattern": "**/*"})
    state = {
        "messages": [
            HumanMessage(content="plan the sprints"),
            AIMessage(content=ANSWER, id="answered"),
            AIMessage(content="", tool_calls=[dict(repeated, id="c0")], id="m1"),
            ToolMessage(content="a listing", tool_call_id="c0"),
            AIMessage(content="Let me try creating the directory.", id="m2"),
            _ai("I'll use the write approach:", [repeated]),
        ]
    }

    assert _ended(_after(state))


def test_an_answer_older_than_the_lookback_is_not_used() -> None:
    """A stage that answered at the very start and has worked since has moved
    on; stopping on that answer would discard the work."""
    repeated = _call("glob", {"pattern": "**/*"})
    state = {
        "messages": [
            AIMessage(content=ANSWER, id="answered"),
            *[AIMessage(content="working", id=f"f{i}") for i in range(35)],
            AIMessage(content="", tool_calls=[dict(repeated, id="c0")], id="m1"),
            ToolMessage(content="a listing", tool_call_id="c0"),
            _ai("still going", [repeated]),
        ]
    }

    assert _after(state) is None


# --- running out of steps -------------------------------------------------


def test_a_stage_nearing_its_ceiling_is_told_to_finish() -> None:
    """Measured on one run: `specialist_testing_2` spent all three of its
    attempts in an edit-run-edit-run loop on a failing suite, using 170 tool
    calls, and never returned its answer. `specialist_ui_ux_0` used 175.
    """
    warning = _running_out_of_room(_turns(45), 60)

    assert "of the 60 model calls" in warning
    assert "Return your structured response now" in warning


@pytest.mark.parametrize(("calls", "limit"), [
    (1, 60), (20, 60),
    # The middleware is built without a limit in some call sites.
    (90, 0),
    # One run's `specialist_ui_ux_0` was warned at 42, 46 ... 62 "of the 60 steps", passed the ceiling and finished
    # normally; six of its seventeen calls told it to stop exploring. The measured 90th percentile is 16 to 27 calls.
    (11, MODEL_CALLS_PER_STAGE), (17, MODEL_CALLS_PER_STAGE), (27, MODEL_CALLS_PER_STAGE),
])
def test_a_healthy_stage_is_never_nagged(calls, limit) -> None:
    assert _running_out_of_room(_turns(calls), limit) == ""


@pytest.mark.parametrize(("calls", "said"), [(28, "28 of the 40 model calls"), (31, "31 of the 40 model calls")])
def test_the_warning_arrives_with_room_left_to_act(calls, said) -> None:
    """Early enough to be actable, late enough not to be noise: a dozen calls before the 40-call limit.

    This has been got wrong twice in opposite directions: counted against a superstep ceiling it fired at the very
    end or never; read from `langgraph_step` it fired from a healthy stage's eleventh call onward.
    """
    assert said in _running_out_of_room(_turns(calls), MODEL_CALLS_PER_STAGE)


def test_the_budget_is_counted_in_model_calls(monkeypatch) -> None:
    """Not in supersteps, and not from `langgraph_step`.

    `recursion_limit` bounds supersteps per *invoke*, and with auto-approve
    every gated tool interrupts and resumes through a fresh invoke - so that
    ceiling is re-armed each time while `langgraph_step` keeps climbing from
    the checkpoint. Reading it made the warning describe a ceiling the stage
    was not approaching.
    """
    import langgraph.config

    from app.agents.settled_answer import _model_calls_used

    monkeypatch.setattr(langgraph.config, "get_config", lambda: {"metadata": {"langgraph_step": 55}})

    assert _model_calls_used([*_turns(7), HumanMessage(content="not a model call")]) == 7


def test_a_schema_failure_still_takes_priority() -> None:
    """A near miss is the more useful thing to say: fixing it ends the stage."""
    messages = [*_turns(50), AIMessage(content='{"status": {"bad": 1}, "reason": "r"}', id="last")]

    sent = _sent(build_settled_answer_middleware(Verdict, "specialist_testing_2", 60), _Request(messages))

    assert "not a valid response" in str(sent[-1])


class _Out(BaseModel):
    summary: str = Field(..., description="x")


def test_a_budget_warning_is_not_logged_as_a_schema_failure(caplog) -> None:
    """Both corrections shared one log line, and it named the wrong thing.

    A budget warning was reported as "sent an answer that does not satisfy its
    schema", naming whatever fields `_LAST_FAILING_FIELDS` happened to hold
    from an earlier, unrelated diagnosis. The two became indistinguishable in the
    log, so "did the budget warning fire?" could not be answered from the record.
    """
    # Left over from some earlier stage's diagnosis, as it would be in a worker.
    settled_answer._LAST_FAILING_FIELDS[:] = ["something.unrelated"]
    request = _Request([HumanMessage(content="do the work"), *[AIMessage(content=f"turn {i}") for i in range(50)]])

    with caplog.at_level(logging.INFO):
        sent = _sent(build_settled_answer_middleware(_Out, "specialist_testing", 60), request)

    assert "model calls this stage is allowed" in str(sent[-1])
    assert "does not satisfy its schema" not in caplog.text
    assert "something.unrelated" not in caplog.text
    assert "close to its model-call budget" in caplog.text


def test_a_schema_failure_is_still_logged_as_one(caplog) -> None:
    request = _Request([HumanMessage(content="go"), AIMessage(content='{"wrong_field": 1}')], response_format=_Out)

    with caplog.at_level(logging.INFO):
        _sent(build_settled_answer_middleware(_Out, "tools_models_architect", 60), request)

    assert "does not satisfy its schema" in caplog.text
    assert "close to its model-call budget" not in caplog.text


# --- the answer the model put in a file -----------------------------------


def test_an_answer_in_a_pending_write_ends_the_stage() -> None:
    """Some models never put the structured response anywhere but a file.

    They call `write_artifact` with the complete, valid answer as `content`,
    the tool refuses, and they call it again. `settled_answer` looked only in the
    message content and these turns have none. Three runs died here, each stopped
    by the run-level repeat guard after five identical requests.
    """
    answer = {"changed_files": ["app.js"], "decisions": [], "tests": ["t"], "verification": []}
    write = _call("write_artifact", {"relative_path": "docs/summary.json", "content": json.dumps(answer, indent=2)})
    state = {"messages": [HumanMessage(content="run the tests"), _ai("", [write])]}

    update = build_settled_answer_middleware(SpecialistOutput, "test_round_0").after_model(state, None)

    assert _ended(update)
    assert "changed_files" in update["messages"][0].content
    assert not update["messages"][0].tool_calls, "the pending call must be dropped"


def test_an_edit_carrying_the_answer_counts_too() -> None:
    answer = {"changed_files": [], "decisions": ["d"], "tests": [], "verification": []}
    edit = _call("edit_artifact", {"relative_path": "docs/x.json", "find": "{}", "replace": json.dumps(answer)})

    assert _ended(build_settled_answer_middleware(SpecialistOutput, "s").after_model({"messages": [_ai("", [edit])]},
                                                                                     None))


@pytest.mark.parametrize(("schema", "path", "content"), [
    # A file that is not this stage's response model is just a file.
    (SpecialistOutput, "app/package.json", '{"name": "app", "version": "1.0.0"}'),
    (SpecialistOutput, "app/README.md", "# Hi\n"),
    (None, "docs/x.json", '{"a": 1}'),
])
def test_an_ordinary_write_does_not_end_the_stage(schema, path, content) -> None:
    write = _call("write_artifact", {"relative_path": path, "content": content})

    assert build_settled_answer_middleware(schema, "s").after_model({"messages": [_ai("", [write])]}, None) is None


# --- a truncated object is an unfinished answer, not a wrong one ----------


def test_a_missing_bracket_is_repaired_into_the_answer() -> None:
    """One run wrote this object fifty-nine times and was refused each time.

    The `defects` array is missing its closing `]`, so the object fails one
    character from the end. Everything the schema requires is present; only the
    punctuation is unfinished.
    """
    truncated = (
        '{"changed_files": ["app.js"], "decisions": ["d"], "tests": ["t"], '
        '"verification": [], "documentation": [], "risks": [], "blockers": [], '
        '"defects": [{"description": "d", "severity": "medium", "owner": "test", '
        '"reproduction_steps": "r", "expected_behavior": "e", '
        '"actual_behavior": "a", "affected_files": ["app.js"]} }'
    )
    write = _call("write_artifact", {"relative_path": "docs/s.json", "content": truncated})

    assert _ended(build_settled_answer_middleware(SpecialistOutput, "s").after_model({"messages": [_ai("", [write])]},
                                                                                     None))


@pytest.mark.parametrize(("text", "repaired"), [
    # `[` then `{` open; the object's `}` is present, the array's `]` is not.
    ('{"a": [1, 2}', '{"a": [1, 2]}'),
    ('{"a": [1, 2]}', None),  # already balanced
    # The truncation usually loses a closer in the middle: the stray `}` is dropped and the array closed; the space
    # beside it is kept, because rewriting the text around it is how bytes get moved.
    ('{"a": [1} ', '{"a": [1 ]}'),
    # A `]` in a value must not close an array that is still open.
    ('{"a": "the ] char", "b": [1', '{"a": "the ] char", "b": [1]}'),
    ('{"a": "oops', '{"a": "oops"}'),
    ("I have finished.", None),
])
def test_a_truncated_object_is_closed_in_the_right_order(text, repaired) -> None:
    assert _repair_json(text) == repaired


def test_repair_cannot_invent_an_answer() -> None:
    """Schema validation is the real test; a repair that breaks it is discarded."""
    # Balanced and valid JSON, but not this schema's answer.
    assert _answer_in(_ai('{"unrelated": 1}'), Verdict) is None
    # Truncated past usefulness: no field survives.
    assert _answer_in(_ai('{"stat'), Verdict) is None


# --- the budget, which used to threaten something that did not happen -----


def _long_state(calls: int, answered: bool = True):
    """A stage `calls` model calls deep, with a pending non-repeating call."""
    pending = _call("run_terminal_command", {"command": ["node", "--test"]})
    messages = [HumanMessage(content="build it")]
    for index in range(calls - 1):
        messages.append(AIMessage(content=(ANSWER if answered and index == calls - 3 else ""), id=f"m{index}"))
    messages.append(_ai("", [pending]))
    return {"messages": messages}


@pytest.mark.parametrize("answered", [True, False])
def test_a_stage_at_its_budget_is_ended(answered) -> None:
    """One run's `specialist_ui_ux_0` was warned on twelve consecutive calls, ignored every one, and ended on a
    `run_terminal_command` at 40; another's `specialist_testing` had no answer, was told it was out of budget 71 times
    and kept running `npm test` for an hour and a half.

    With no answer, ending discards nothing: it ends the spending, and the graph's own recovery retries the stage on
    a fresh conversation. This used to assert that a stage with no answer was left alone - the hole the run fell
    through.
    """
    middleware = build_settled_answer_middleware(Verdict, "s", MODEL_CALLS_PER_STAGE)

    assert _ended(middleware.after_model(_long_state(MODEL_CALLS_PER_STAGE + 1, answered=answered), None))


@pytest.mark.parametrize(("limit", "calls"), [(MODEL_CALLS_PER_STAGE, MODEL_CALLS_PER_STAGE - 10), (0, 200)])
def test_under_the_budget_or_with_none_repetition_is_still_required(limit, calls) -> None:
    """A stage that answered early and is still working must not be cut off."""
    middleware = build_settled_answer_middleware(Verdict, "s", limit)

    assert middleware.after_model(_long_state(calls), None) is None


def test_the_warning_describes_what_actually_happens() -> None:
    """Two outcomes, and the warning has to name the one this stage is facing.

    A stage at its limit is ended *only if* an answer is already written. With none,
    it runs on to the graph's step ceiling and is started again from an empty
    conversation. Measured across runs 60-67, eleven stages reached the warning and
    made 61 further model calls between them, one running to 57 against a limit of
    40 - having been told that 40 was where it ended.
    """
    warning = _running_out_of_room(_turns(45), 60, Verdict)

    assert "have NOT written a structured response" in warning
    assert "started again from an empty conversation" in warning
    assert "this stage ends with whatever answer you have already written" not in warning


def test_a_stage_that_has_an_answer_is_told_the_gentler_truth() -> None:
    """It really does end with that answer, so saying it would be restarted lies."""
    warning = _running_out_of_room([*_turns(45), AIMessage(content=ANSWER, id="m-answer")], 60, Verdict)

    assert "already written an answer" in warning
    assert "started again from an empty conversation" not in warning


# --- the log has to name the fault, not the nearest fault ------------------


def test_a_prose_answer_is_not_reported_as_a_schema_failure():
    """Measured live on one run: the log said "sent an answer that does not satisfy its schema (unknown)".

    The stage had answered with no JSON object at all, a different fault with a
    different fix, and "(unknown)" was an empty field list left over from whatever
    diagnosed last.
    """
    why = _why_it_was_not_accepted(AIMessage(content="## Changed files\n\n- app.js\n", id="m"), Verdict)

    assert why
    assert settled_answer._LAST_FAILURE_KIND == "no-json"
    assert settled_answer._LAST_FAILING_FIELDS == []


def test_one_stages_diagnosis_does_not_describe_the_next():
    """A module-level diagnosis that survives its own call is a false report."""
    _why_it_was_not_accepted(AIMessage(content='{"verdict": {"nested": true}}', id="m"), Verdict)
    assert settled_answer._LAST_FAILURE_KIND == "schema" and settled_answer._LAST_FAILING_FIELDS

    _why_it_was_not_accepted(AIMessage(content=ANSWER, id="m"), Verdict)

    assert settled_answer._LAST_FAILING_FIELDS == []
    assert settled_answer._LAST_FAILURE_KIND == ""
