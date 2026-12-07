"""A full, unclipped record of a run, for opening it again later.

The event stream is a UI feed: it clips at 2,000 characters, carries tool
output as the tool produced it rather than as the model received it, and has
never recorded the prompts. Each of those cost diagnosis time in one session -
a notice past the clip read as "no note fired", middleware notices were
mis-measured until a live agent was driven by hand, and "largest model output"
came back as the clip rather than the model.
"""

from __future__ import annotations

import uuid

from typing import Any

import pytest

from app.observability import transcript
from app.observability.transcript import (
    FULL_CONVERSATION_EVERY,
    MAX_CONVERSATIONS_TRACKED,
    MAX_FIELD_CHARS,
    read_transcript,
    record,
    render_transcript,
    transcript_path,
    transcripts_enabled,
)
from app.tracing import APP_RUN_ID_KEY, APP_STAGE_KEY


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.delenv("RUN_TRANSCRIPT", raising=False)
    return tmp_path


def test_an_entry_round_trips() -> None:
    record("run-1", "product_manager", "model_request",
           messages=[{"role": "human", "content": "Build a to-do app."}])

    entries = read_transcript("run-1")

    assert len(entries) == 1
    assert entries[0]["kind"] == "model_request"
    assert entries[0]["messages"][0]["content"] == "Build a to-do app."
    assert entries[0]["stage"] == "product_manager"


def test_nothing_is_clipped_at_the_event_feed_s_limit() -> None:
    """The whole reason this exists beside the event stream."""
    body = "x" * 50_000

    record("run-1", "s", "tool_result", content=body)

    assert read_transcript("run-1")[0]["content"] == body


def test_a_field_past_the_cap_says_how_much_is_missing() -> None:
    """Truncation is recorded, never silent - a silent cut is what made the
    event stream misleading rather than merely partial."""
    body = "y" * (MAX_FIELD_CHARS + 5_000)

    record("run-1", "s", "tool_result", content=body)
    kept = read_transcript("run-1")[0]["content"]

    assert len(kept) < len(body)
    assert "5,000 further characters not recorded" in kept
    assert f"{MAX_FIELD_CHARS + 5000:,} characters" in kept


def test_a_torn_line_does_not_cost_the_entries_before_it() -> None:
    """A run killed mid-write leaves one, and the rest is still the record."""
    record("run-1", "s", "note", text="first")
    record("run-1", "s", "note", text="second")
    path = transcript_path("run-1")
    with path.open("a", encoding="utf-8") as handle:
        handle.write('{"kind": "note", "text": "tor')

    entries = read_transcript("run-1")

    assert [e["text"] for e in entries] == ["first", "second"]


def test_a_value_that_will_not_serialise_keeps_the_entry() -> None:
    record("run-1", "s", "note", obj=object())

    entries = read_transcript("run-1")

    assert len(entries) == 1
    assert entries[0]["kind"] == "note"


def test_kinds_can_be_filtered() -> None:
    record("run-1", "s", "model_request", messages=[])
    record("run-1", "s", "tool_call", tool="ls")
    record("run-1", "s", "tool_result", tool="ls", content="a")

    assert len(read_transcript("run-1", {"tool_call", "tool_result"})) == 2


def test_it_can_be_switched_off(monkeypatch) -> None:
    monkeypatch.setenv("RUN_TRANSCRIPT", "false")

    assert not transcripts_enabled()
    record("run-1", "s", "note", text="x")
    assert read_transcript("run-1") == []


def test_a_run_with_no_transcript_reads_as_empty() -> None:
    assert read_transcript("never-ran") == []
    assert "No transcript" in render_transcript("never-ran")


def test_the_rendered_form_shows_both_sides_of_a_turn() -> None:
    record("run-1", "pm", "model_request",
           messages=[{"role": "human", "content": "Build it."}])
    record("run-1", "pm", "model_response", text="",
           tool_calls=[{"name": "read_file", "args": {"file_path": "/a.md"}}],
           usage={"input_tokens": 10}, finish_reason="tool_calls")
    record("run-1", "pm", "tool_call", tool="read_file", args={"file_path": "/a.md"})
    record("run-1", "pm", "tool_result", tool="read_file", content="# A")

    rendered = render_transcript("run-1")

    assert "### stage: pm" in rendered
    assert "Build it." in rendered
    assert "calls read_file" in rendered
    assert "# A" in rendered


def test_a_run_id_cannot_escape_the_transcript_directory(tmp_path) -> None:
    """The id reaches this from a request; a path separator in it must not
    place the file somewhere else."""
    path = transcript_path("../../etc/passwd")

    assert path is not None
    assert path.parent == tmp_path / "transcripts"
    assert "/" not in path.name.replace(".jsonl", "")


def _a_listing() -> Any:
    from langchain_core.messages import AIMessage

    return AIMessage(content="", tool_calls=[{"name": "ls", "args": {"path": "/"}, "id": "ls-1", "type": "tool_call"}])


def test_both_halves_of_the_record_are_wired(tmp_path) -> None:
    """The callback records prompts and replies; the middleware records tool
    results after the notices. Neither alone is the record."""
    from app.server.agent_stream import build_activity_callbacks
    from workflow_nodes import a_role_agent, an_answer

    a_role_agent(tmp_path, _a_listing(), an_answer(), config={
        "configurable": {APP_RUN_ID_KEY: "run-9"}, "callbacks": build_activity_callbacks("run-9", "specialist_backend_0")})

    entries = read_transcript("run-9")
    assert any(entry["kind"] == "model_request" for entry in entries)
    assert any(entry["kind"] == "tool_result" and entry.get("tool") == "ls" for entry in entries)


@pytest.mark.parametrize(("configured", "filed_under"), [
    ("specialist_testing_1", "specialist_testing_1"),
    ("", "implementation"),
    (None, "implementation"),
], ids=["the-live-stage", "an-empty-stage", "no-stage"])
def test_a_tool_call_is_filed_under_the_stage_that_made_it_not_the_agent_s_phase(tmp_path, configured, filed_under):
    """One role agent is built once and invoked for many stages; the stage running is only known at invoke time.
    Measured across seven runs before it: 93% of tool records said `implementation` or `intake` while the model
    call that asked for them named the specialist, so every "which stage spent these calls" question read wrong."""
    from workflow_nodes import a_role_agent, an_answer

    configurable = {APP_RUN_ID_KEY: "run-8", **({} if configured is None else {APP_STAGE_KEY: configured})}
    a_role_agent(tmp_path, _a_listing(), an_answer(), stage="implementation", config={"configurable": configurable})

    assert [entry["stage"] for entry in read_transcript("run-8", {"tool_result"})] == [filed_under]


class _AnswersOnTheReminder:
    """A role agent that gives no answer to its request and answers the reminder:
    both of the workflow's own invocations of an inner agent, in one stage."""

    def __init__(self):
        self.configs = []

    def invoke(self, request, config=None):  # noqa: ARG002
        self.configs.append(config)
        return {"messages": [], "structured_response": "answer" if len(self.configs) > 1 else None}


def _a_stage_runs(tmp_path, agent, **state):
    from types import SimpleNamespace

    from app.graph.workflow import _run_gated_agent

    return _run_gated_agent(
        {"stage": "specialist_ui_ux_0", "repository": SimpleNamespace(root_path=str(tmp_path)), **state},
        {"configurable": {"thread_id": "outer", APP_RUN_ID_KEY: "run-7"}},
        stage_name="specialist_ui_ux_0", agent=agent, initial_request={"messages": [{"role": "user", "content": "test"}]},
        output_key="out", next_stage="next",
    )


def test_every_inner_invocation_carries_the_run_id_and_the_stage(tmp_path) -> None:
    """Two call sites, and a third would otherwise be written without them -
    which is how the transcript came to record half a run, and a run's calls
    under the wrong stage names.

    Both the stage's own invoke and the reminder asking it for its answer carry
    the run id, the stage and the stage's conversation. (`agent.get_state` may
    still take a bare thread id: it reads a checkpoint and runs no middleware.)
    """
    agent = _AnswersOnTheReminder()

    update = _a_stage_runs(tmp_path, agent)

    assert update["out"] == "answer" and len(agent.configs) == 2
    for config in agent.configs:
        assert config["configurable"][APP_RUN_ID_KEY] == "run-7"
        assert config["configurable"][APP_STAGE_KEY] == "specialist_ui_ux_0"
    assert agent.configs[0]["configurable"]["thread_id"] == agent.configs[1]["configurable"]["thread_id"]


def test_the_resume_after_an_approval_carries_the_run_id_too(tmp_path) -> None:
    """Every gated tool executes on the resume, not on the turn that proposed it.

    write_artifact, edit_artifact and run_terminal_command all pause for a
    decision and then run when the run resumes. A resume config without the run
    id makes exactly the tools that change something invisible: on one run
    the event stream recorded 47 tool calls and the transcript 7, all read-only.
    """
    from langchain_core.messages import AIMessage
    from langgraph.checkpoint.memory import InMemorySaver

    from app.agents.approval import resume_with_decision
    from workflow_nodes import a_role_agent, a_scripted_model, an_answer

    write = AIMessage(content="", tool_calls=[{"name": "write_artifact", "id": "w-1", "type": "tool_call",
                                               "args": {"relative_path": "notes.txt", "content": "kept\n"}}])
    _, agent = a_role_agent(tmp_path, model=a_scripted_model(write, an_answer()), checkpointer=InMemorySaver())
    agent.invoke({"messages": [{"role": "user", "content": "Go."}]}, {"configurable": {"thread_id": "t"}})

    resume_with_decision(agent, "t", {"type": "approve"}, run_id="run-7")

    assert (tmp_path / "notes.txt").read_text() == "kept\n"
    assert any(entry["kind"] == "tool_result" and entry.get("tool") == "write_artifact"
               for entry in read_transcript("run-7"))


def test_the_workflow_passes_the_run_id_and_the_stage_when_resuming(tmp_path, monkeypatch) -> None:
    resumed = []
    monkeypatch.setattr(
        "app.graph.workflow.resume_with_decision",
        lambda *args, **kwargs: resumed.append(kwargs) or {"messages": [], "structured_response": "answer"},
    )

    _a_stage_runs(tmp_path, _AnswersOnTheReminder(),
                  pending_decision={"type": "approve"}, pending_inner_thread_id="outer:specialist_ui_ux_0:1")

    assert resumed[0]["run_id"] == "run-7" and resumed[0]["stage"] == "specialist_ui_ux_0"


# --- what each model request records ----------------------------------------


def _requested(stage: str, *conversations: list[dict], **kwargs: Any) -> list[dict]:
    """The model requests the transcript keeps for `conversations`, sent in turn by `stage` of a fresh run."""
    run_id = f"run-{uuid.uuid4().hex[:8]}"
    callback = transcript.build_transcript_callback(run_id, stage)
    for conversation in conversations:
        callback.on_chat_model_start({"name": "ChatOpenAI"}, [conversation], **kwargs)
    return read_transcript(run_id, {"model_request"})


def test_the_tools_a_call_offered_are_recorded() -> None:
    """Part of the prompt in every sense that matters, and it was not recorded.

    "Why did this stage never call `run_validation`?" cannot be answered from a
    transcript that does not say whether `run_validation` was on the table.
    """
    offered = {"tools": [{"type": "function", "function": {"name": "read_file"}},
                         {"type": "function", "function": {"name": "write_artifact"}}]}

    (entry,) = _requested("specialist_backend_0", [], invocation_params=offered)

    assert entry["tools"] == ["read_file", "write_artifact"]


@pytest.mark.parametrize(
    "kwargs",
    [
        {},
        {"invocation_params": {}},
        {"invocation_params": {"tools": None}},
        {"invocation_params": {"tools": ["not a dict"]}},
        {"invocation_params": {"tools": [{"function": None}]}},
    ],
)
def test_a_call_with_no_tools_or_an_unexpected_shape_records_an_empty_list(kwargs) -> None:
    (entry,) = _requested("product_manager", [], **kwargs)

    assert entry["tools"] == []


# A model request carries the whole conversation, and the record kept every copy. Measured on one run mid-run: a
# 36.6 MB transcript, of which 279 `model_request` entries were 33.4 MB, growing with the SQUARE of a stage's length.
# Each request now records what it added, and `carried` says how many earlier messages it resent unchanged.


def _grown(n: int) -> list[dict]:
    return [{"role": "human", "content": f"m{i}"} for i in range(n)]


def _as_recorded(entries: list[dict]) -> list[tuple[list[dict], int]]:
    return [(entry["messages"], entry["carried"]) for entry in entries]


def test_every_message_is_recorded_exactly_once_and_the_conversation_stays_knowable() -> None:
    """`carried + len(messages)` is the length the model saw: the record is still complete."""
    entries = _requested("s", *(_grown(length) for length in range(1, 12)))

    seen: list[dict] = []
    for messages, carried in _as_recorded(entries):
        assert carried == len(seen)
        seen.extend(messages)
    assert seen == _grown(11)


def test_a_rewritten_history_records_the_whole_conversation() -> None:
    """Compaction replaces earlier messages; a delta against it would lie."""
    compacted = [{"role": "human", "content": "summary of the above"}]

    assert _as_recorded(_requested("s", _grown(6), compacted))[1] == (compacted, 0)


def test_a_changed_message_ends_the_shared_prefix_there() -> None:
    """Only what still matches is carried; the rest is recorded again."""
    edited = _grown(4)
    edited[1] = {"role": "human", "content": "changed"}

    assert _as_recorded(_requested("s", _grown(3), edited))[1] == (edited[1:], 1)


def test_a_message_injected_at_the_end_does_not_defeat_it() -> None:
    """The bug that made the first version trim nothing at all.

    Several middlewares append to the request without persisting it - the
    workspace digest on every call, the settled-answer correction, the
    response reminder. So the model sees `history + injected`, and the next
    call sees `history + new turns + injected`, with the injected message at
    a different index. A strict "is the old list a prefix of the new one"
    test failed on every call: measured live, five consecutive requests with
    `carried=0` and nothing trimmed.
    """
    digest = {"role": "human", "content": "the workspace as it stands"}

    recorded = _as_recorded(_requested("s", [*_grown(3), digest], [*_grown(5), digest]))

    assert recorded[1] == ([*_grown(5)[3:], digest], 3)


def test_a_full_copy_is_written_regularly() -> None:
    """So a chain broken by a crash self-heals within a bounded window."""
    entries = _requested("s", *(_grown(length) for length in range(1, FULL_CONVERSATION_EVERY + 4)))

    assert sum(1 for _, carried in _as_recorded(entries) if carried == 0) >= 2, "the first, and at least one refresh"


def _sent_by_stages(*requests: tuple[str, list[dict]]) -> list[tuple[list[dict], int]]:
    run_id = f"run-{uuid.uuid4().hex[:8]}"
    for stage, conversation in requests:
        transcript.build_transcript_callback(run_id, stage).on_chat_model_start({}, [conversation])
    return _as_recorded(read_transcript(run_id, {"model_request"}))


def test_two_stages_do_not_share_a_prefix() -> None:
    assert _sent_by_stages(("stage-a", _grown(4)), ("stage-b", _grown(2)))[1] == (_grown(2), 0)


def test_what_it_tracks_is_bounded() -> None:
    """A worker process runs many stages and this must not grow with them: the oldest is forgotten."""
    many = [(f"stage-{n}", _grown(2)) for n in range(MAX_CONVERSATIONS_TRACKED + 1)]

    assert _sent_by_stages(*many, ("stage-0", _grown(3)))[-1] == (_grown(3), 0)
