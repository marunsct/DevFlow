"""Runner lifecycle: dispatch, atomic transitions, cancellation and the run loop.

The run loop is where several of the worst defects lived, and it was the least
covered module in the project. The graph is faked here so the loop's own control
flow is what gets exercised, not an LLM.
"""

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from app.server.events import EventBus
from app.server.runner import (
    RunConflict,
    RunRecord,
    WorkflowRunner,
    _api_status,
    _applicable_overrides,
    _public_model_overrides,
)
from app.state import RepositoryContext


@pytest.fixture
def runner(run_store, redis_container, monkeypatch):
    from app.server.redis_client import reset_clients

    reset_clients()
    monkeypatch.setenv("CHECKPOINTER_TYPE", "memory")
    return WorkflowRunner(EventBus(), run_store=run_store)


@pytest.fixture
def dispatched(monkeypatch):
    """Capture Celery dispatches instead of enqueuing them."""
    calls = []

    class _AsyncResult:
        id = "task-1"

    def _delay(**kwargs):
        calls.append(kwargs)
        return _AsyncResult()

    import app.server.tasks as tasks_module

    monkeypatch.setattr(tasks_module.execute_workflow_run, "delay", _delay)
    return calls


def _register(runner, run_id="run-1", **overrides):
    record = runner.register_run(
        run_id=run_id,
        thread_id=f"thread-{run_id}",
        document_names=["brief.md"],
        document_paths=["/tmp/brief.md"],
        owner="alice",
        tenant_id="acme",
    )
    if overrides:
        for key, value in overrides.items():
            setattr(record, key, value)
        runner.run_store.save(record)
    return record


def _repository(tmp_path):
    return RepositoryContext(root_path=str(tmp_path), branch="main", commit="abc", status="clean")


def _watch_events(runner, monkeypatch):
    published, closed = [], []

    async def _capture(run_id, event):
        published.append(event)

    async def _close(run_id):
        closed.append(run_id)

    monkeypatch.setattr(runner.event_bus, "publish", _capture)
    monkeypatch.setattr(runner.event_bus, "close", _close)
    return published, closed


# ---------------------------------------------------------------------------
# Stage mapping and model overrides
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("stage", "expected"),
    [
        ("complete", "completed"),
        ("failed", "failed"),
        ("awaiting_approval:product_manager", "waiting_for_approval"),
        ("awaiting_user_review:sprint", "waiting_for_review"),
        ("product_manager", "running"),
    ],
)
def test_stage_maps_to_api_status(stage, expected):
    assert _api_status(stage) == expected


@pytest.mark.parametrize(
    ("overrides", "kept"),
    [
        # Keys must not reach the metadata table or the Celery broker.
        ({"model_name": "gpt-4o", "openai_api_key": "sk-secret", "anthropic_api_key": "sk-ant",
          "google_api_key": "goog", "llm_provider": "openai"}, {"model_name": "gpt-4o", "llm_provider": "openai"}),
        ({"model_name": None}, {}),
        (None, {}),
        # The model and provider are experiment choices and are pinned; a base URL
        # is where the model happens to be hosted, and pinning it meant relocating
        # the model server permanently broke every existing run on resume.
        ({"llm_provider": "local", "model_name": "qwen-30b", "openai_base_url": "http://old-host:1234/v1"},
         {"llm_provider": "local", "model_name": "qwen-30b"}),
    ],
)
def test_a_run_pins_its_model_choice_and_nothing_else(overrides, kept):
    assert _public_model_overrides(overrides) == kept


@pytest.mark.parametrize(
    ("stored", "applied"),
    [
        # Rows written earlier still carry a base URL; it must not be applied.
        ({"llm_provider": "local", "model_name": "qwen-30b", "openai_base_url": "http://host-that-moved:1234/v1"},
         {"llm_provider": "local", "model_name": "qwen-30b"}),
        ({"model_name": "m", "openai_api_key": "sk-secret"}, {"model_name": "m"}),
    ],
)
def test_a_stored_run_applies_only_its_model_choice(stored, applied):
    assert _applicable_overrides(stored) == applied


# ---------------------------------------------------------------------------
# Registration and dispatch
# ---------------------------------------------------------------------------


def test_registering_persists_ownership_and_defaults_to_attended(runner):
    record = _register(runner)
    loaded = runner.run_store.load(record.run_id)
    assert (loaded.owner, loaded.tenant_id, loaded.status, loaded.auto_approve) == ("alice", "acme", "created", False)


async def test_starting_dispatches_and_records_the_task_id(runner, dispatched, tmp_path):
    _register(runner)

    await runner.start_run(
        "run-1", document=None, repository=_repository(tmp_path), model_overrides={"model_name": "gpt-4o"}
    )

    assert dispatched[0]["run_id"] == "run-1"
    assert dispatched[0]["resume"] is False
    record = runner.run_store.load("run-1")
    assert record.status == "running"
    assert record.task_id == "task-1"
    # Overrides are persisted now; they used to be built and silently dropped.
    assert record.model_overrides == {"model_name": "gpt-4o"}


async def test_starting_twice_conflicts(runner, dispatched, tmp_path):
    _register(runner)
    await runner.start_run("run-1", document=None, repository=_repository(tmp_path))

    with pytest.raises(RunConflict):
        await runner.start_run("run-1", document=None, repository=_repository(tmp_path))


async def test_only_a_failed_run_can_be_resumed(runner, dispatched):
    _register(runner, status="running")
    with pytest.raises(RunConflict):
        await runner.resume_run("run-1")

    _register(runner, run_id="run-2", status="failed", error="boom")
    await runner.resume_run("run-2")
    assert runner.run_store.load("run-2").status == "running"
    assert runner.run_store.load("run-2").error is None


async def test_an_approval_is_only_accepted_while_waiting(runner, dispatched):
    _register(runner, status="running")
    with pytest.raises(RunConflict):
        await runner.submit_approval("run-1", {"type": "approve"})

    _register(runner, run_id="run-2", status="waiting_for_approval")
    await runner.submit_approval("run-2", {"type": "approve"})
    assert dispatched[-1]["decision_payload"]["type"] == "approval"


async def test_a_double_submitted_approval_is_refused(runner, dispatched):
    """Both submissions used to pass the read-then-write guard and dispatch."""
    _register(runner, status="waiting_for_approval")
    await runner.submit_approval("run-1", {"type": "approve"})

    with pytest.raises(RunConflict):
        await runner.submit_approval("run-1", {"type": "approve"})
    assert len(dispatched) == 1


async def test_a_review_is_only_accepted_while_waiting(runner, dispatched):
    _register(runner, status="waiting_for_review")
    await runner.submit_review("run-1", {"type": "approve"})
    assert dispatched[-1]["decision_payload"]["type"] == "review"


# ---------------------------------------------------------------------------
# Cancellation
# ---------------------------------------------------------------------------


async def test_cancelling_a_paused_run_marks_it_terminal(runner, monkeypatch):
    _register(runner, status="waiting_for_approval", task_id="task-9")

    revoked = []
    import app.server.tasks as tasks_module

    monkeypatch.setattr(tasks_module.celery_app.control, "revoke", lambda task_id, **kw: revoked.append(task_id))

    await runner.cancel_run("run-1")

    record = runner.run_store.load("run-1")
    assert record.status == "cancelled"
    assert record.cancel_requested is True
    # The task is actually revoked; cancel used to be advisory only.
    assert revoked == ["task-9"]


async def test_cancelling_a_terminal_run_is_a_no_op(runner):
    _register(runner, status="completed")
    await runner.cancel_run("run-1")
    assert runner.run_store.load("run-1").status == "completed"


async def test_cancelling_a_running_run_no_worker_runs_marks_it_terminal(runner, monkeypatch):
    """Left "running" by a restart, with no worker running it, a cancel used to be flagged and never acted on:
    each cancel touched the run, so orphan recovery kept judging it too recent to be abandoned."""
    _register(runner, status="running", task_id="task-7")

    import app.server.runner as runner_module
    import app.server.tasks as tasks_module

    monkeypatch.setattr(tasks_module.celery_app.control, "revoke", lambda *a, **k: None)
    monkeypatch.setattr(runner_module, "_a_worker_is_running", lambda task_id: False)

    await runner.cancel_run("run-1")
    assert runner.run_store.load("run-1").status == "cancelled"


async def test_a_run_a_worker_is_running_is_left_for_it_to_stop(runner, monkeypatch):
    """A running worker stops at its next checkpoint rather than being killed
    mid-write, so the status stays 'running' until it acknowledges."""
    _register(runner, status="running", task_id="task-6")

    import app.server.runner as runner_module
    import app.server.tasks as tasks_module

    monkeypatch.setattr(tasks_module.celery_app.control, "revoke", lambda *a, **k: None)
    monkeypatch.setattr(runner_module, "_a_worker_is_running", lambda task_id: True)

    await runner.cancel_run("run-1")
    assert runner.run_store.load("run-1").status == "running" and runner.run_store.is_cancel_requested("run-1")


# ---------------------------------------------------------------------------
# The run loop
# ---------------------------------------------------------------------------


class _FakeGraph:
    """Returns a scripted sequence of states, one per invoke."""

    def __init__(self, states):
        self._states = list(states)
        self.invocations = 0

    def invoke(self, _input, _config=None):
        self.invocations += 1
        return self._states.pop(0) if self._states else {"stage": "complete"}


@pytest.mark.parametrize(
    ("stage", "status"),
    [
        ("complete", "completed"),
        ("awaiting_approval:product_manager", "waiting_for_approval"),
        ("awaiting_user_review:sprint", "waiting_for_review"),
    ],
)
async def test_a_terminal_or_paused_state_stops_the_loop(runner, stage, status):
    record = _register(runner, status="running")

    await runner._handle_state(record, _FakeGraph([]), {"stage": stage}, {})

    assert runner.run_store.load("run-1").status == status


async def test_a_failed_state_records_the_error(runner):
    record = _register(runner, status="running")

    await runner._handle_state(record, _FakeGraph([]), {"stage": "failed", "error": "nope"}, {})

    stored = runner.run_store.load("run-1")
    assert (stored.status, stored.error) == ("failed", "nope")


async def test_a_mid_flight_state_re_invokes_rather_than_spinning(runner):
    """The loop used to `continue` without re-invoking, republishing the same
    event MAX_GATES times and then reporting a gate-limit failure that had not
    occurred.

    A graph that moves through more than one stage also reaches the line that
    records the previous stage's duration, which once named a function that did
    not exist: every run died on `NameError` at its first transition.
    """
    record = _register(runner, status="running")
    graph = _FakeGraph([{"stage": "tools_models"}, {"stage": "complete"}])

    await runner._handle_state(record, graph, {"stage": "product_manager"}, {})

    assert graph.invocations == 2
    stored = runner.run_store.load("run-1")
    assert (stored.status, stored.error) == ("completed", None)


async def test_a_cancellation_request_stops_the_loop(runner):
    record = _register(runner, status="running")
    runner.run_store.request_cancel("run-1", datetime.now(timezone.utc).isoformat())

    await runner._handle_state(record, _FakeGraph([]), {"stage": "product_manager"}, {})

    assert runner.run_store.load("run-1").status == "cancelled"


# ---------------------------------------------------------------------------
# The status recorded when an invoke raises
# ---------------------------------------------------------------------------
#
# A node that raises is never checkpointed, so the graph is still parked exactly
# where it was before the attempt. Recording a flat "failed" desynchronised the
# row from the graph and made the run unreachable: the UI offers Resume for a
# failed run, but Resume cannot clear an approval gate, and /approve refuses
# anything whose status is not `waiting_for_approval`.


def _parked(stage, auto_approve=False):
    return RunRecord(run_id="run-x", thread_id="thread-x", document_names=[], document_paths=[],
                     current_stage=stage, auto_approve=auto_approve)


@pytest.mark.parametrize(
    ("stage", "auto_approve", "expected"),
    [
        ("awaiting_approval:principal_architect", False, "waiting_for_approval"),
        ("awaiting_user_review:specification", False, "waiting_for_review"),
        ("principal_architect", False, "failed"),
        ("", False, "failed"),
        # The mirror-image deadlock: an unattended run has no approval route, so
        # `waiting_for_approval` closed /approve *and* /resume at once and a real
        # run lost 25 minutes of work with no way back in except cloning it.
        ("awaiting_approval:principal_architect", True, "failed"),
        # Auto-approve covers artifact writes, not review sessions.
        ("awaiting_user_review:specification", True, "waiting_for_review"),
    ],
)
def test_failure_status_follows_the_stage_the_graph_is_parked_on(runner, stage, auto_approve, expected):
    assert runner._status_after_failure(_parked(stage, auto_approve)) == expected


@pytest.mark.parametrize(
    ("stage", "auto_approve", "answers_its_own_gate"),
    [
        # Resume alone re-enters the paused gate and is refused: a parked run needs
        # a decision, and an unattended run has no one to give it but itself.
        ("awaiting_approval:principal_architect", True, True),
        # A supervised run has a person who can answer; asking them is correct.
        ("awaiting_approval:principal_architect", False, False),
        # A review needs a human whether or not writes are auto-approved.
        ("awaiting_user_review:specification", True, False),
        # Not parked at all: this is a genuine retry.
        ("principal_architect", True, False),
        ("", True, False),
    ],
)
def test_only_an_unattended_run_parked_on_a_gate_resumes_by_answering_it(runner, stage, auto_approve,
                                                                         answers_its_own_gate):
    assert runner._resume_means_answering_own_gate(_parked(stage, auto_approve)) is answers_its_own_gate


# ---------------------------------------------------------------------------
# The auto-approval ceilings
# ---------------------------------------------------------------------------
#
# Only an unattended run gets near these. A supervised run returns to the human
# at each gate, ending the segment; an unattended one answers every gate itself
# and does the whole build in one segment.


def test_the_gate_ceilings_are_sized_from_measured_runs():
    """Each bound below was set by a measured run.

    - 200 gates was sized for a supervised run and stopped real unattended builds part-way.
    - One unattended run spent all 1000 of its gates on one stage, so one stage gets
      well under a third of the run; but a code-writing specialist used 26 gates of
      genuine progress and was killed by a ceiling of 25.
    - Looping is caught by repetition, well before a busy stage trips anything.
    - A loop is answered by denial before the run is ended (one run that had already
      finished a sprint was killed for writing a reasonable `docs/blocker.md` five
      times), but a denied loop cannot spin forever.
    - A graph with nothing to resume spun 1000 times in five seconds; a graph with
      work makes progress on the first re-invoke.
    """
    from app.server.runner import (
        MAX_GATES,
        MAX_GATES_PER_STAGE,
        MAX_IDENTICAL_GATES,
        MAX_IDLE_REINVOKES,
        MAX_LOOPS_ANSWERED_BY_DENIAL,
    )

    assert MAX_GATES >= 1000
    assert 40 < MAX_GATES_PER_STAGE < MAX_GATES / 3
    assert MAX_IDENTICAL_GATES < MAX_GATES_PER_STAGE / 10
    assert MAX_LOOPS_ANSWERED_BY_DENIAL >= 1
    assert MAX_LOOPS_ANSWERED_BY_DENIAL * (MAX_IDENTICAL_GATES + 1) < 40
    assert 1 <= MAX_IDLE_REINVOKES <= 5 and MAX_IDLE_REINVOKES < MAX_GATES / 100


@pytest.mark.parametrize(
    ("variable", "reader"),
    [("WORKFLOW_MAX_GATES", "_max_gates"), ("WORKFLOW_MAX_GATES_PER_STAGE", "_max_gates_per_stage")],
)
def test_the_gate_ceilings_are_configurable(monkeypatch, variable, reader):
    """Read through the function rather than by reloading the module: a reload
    rebinds `RunConflict`, and every `except RunConflict` silently stops matching."""
    import app.server.runner as runner_module

    monkeypatch.setenv(variable, "42")

    assert getattr(runner_module, reader)() == 42


def test_a_malformed_per_stage_ceiling_falls_back(monkeypatch):
    from app.server.runner import _max_gates_per_stage

    monkeypatch.setenv("WORKFLOW_MAX_GATES_PER_STAGE", "lots")
    fallback = _max_gates_per_stage()

    monkeypatch.delenv("WORKFLOW_MAX_GATES_PER_STAGE")
    assert fallback == _max_gates_per_stage()


@pytest.mark.asyncio
async def test_exhausting_the_gate_ceiling_is_reported(runner, monkeypatch):
    """The failure an unattended run is most likely to hit, and a graph that never
    settles must stop rather than loop forever.

    It used to be recorded silently - the row said "failed" while no event was
    published and the stream was never closed - so a UI watching the run waited
    forever for something that had already stopped.
    """
    import app.server.runner as runner_module

    monkeypatch.setattr(runner_module, "MAX_GATES", 2)
    record = _register(runner, "run-gates")
    record.auto_approve = True
    published, closed = _watch_events(runner, monkeypatch)

    # Stages that change each round, so the loop genuinely exhausts its rounds.
    # A graph returning one unchanging stage is the idle-spin case below.
    class _EndlessGraph:
        def __init__(self):
            self.calls = 0

        def invoke(self, _input, config=None):
            self.calls += 1
            return {"stage": "product_manager" if self.calls % 2 else "tools_models"}

    await runner._handle_state(record, _EndlessGraph(), {"stage": "product_manager"}, {})

    assert record.status == "failed"
    assert "automatic approvals" in record.error
    assert any(e.event_type == "error" for e in published), "no error event was published"
    assert closed == ["run-gates"], "the event stream was never closed"


@pytest.mark.asyncio
async def test_a_graph_with_nothing_to_resume_is_caught_quickly(runner, monkeypatch):
    """`graph.invoke(None, ...)` runs something only when the thread has a task
    pending. Bounded only by MAX_GATES, a graph with none spun 1000 times in five
    seconds and reported "Stopped after 1000 automatic approvals" when not one
    approval had happened."""
    import app.server.runner as runner_module

    monkeypatch.setattr(runner_module, "MAX_GATES", 500)
    record = _register(runner, "run-stalled")
    record.auto_approve = True
    _, closed = _watch_events(runner, monkeypatch)

    class _NothingToResume:
        def __init__(self):
            self.calls = 0

        def invoke(self, _input, config=None):
            self.calls += 1
            return {"stage": "milestone_review"}

    graph = _NothingToResume()
    await runner._handle_state(record, graph, {"stage": "milestone_review"}, {})

    assert record.status == "failed"
    assert "without running anything" in record.error
    assert "no pending work to resume" in record.error
    assert graph.calls <= runner_module.MAX_IDLE_REINVOKES + 2, f"spun {graph.calls} times before noticing"
    assert "automatic approvals" not in record.error, "reported as the wrong failure"
    assert closed == ["run-stalled"], "the event stream was never closed"


# ---------------------------------------------------------------------------
# An unattended run is not waiting for anyone
# ---------------------------------------------------------------------------
#
# The status was persisted from the stage before the auto-approve branch ran. The
# row said "waiting_for_approval" while the gate cleared itself, which showed an
# approval modal and satisfied `submit_approval`'s compare-and-set guard,
# dispatching a second Celery task onto a thread the first was still driving.


@pytest.mark.parametrize(
    ("stage", "auto_approve", "status"),
    [
        ("awaiting_approval:product_manager", True, "running"),
        ("awaiting_approval:tools_models", False, "waiting_for_approval"),
        # auto_approve answers artifact writes; review points are `review_policy`.
        ("awaiting_user_review:sprint", True, "waiting_for_review"),
        ("complete", True, "completed"),
        ("failed", True, "failed"),
        ("scrum_master", True, "running"),
    ],
)
def test_an_unattended_run_is_never_persisted_as_waiting_for_approval(stage, auto_approve, status):
    from app.server.runner import _stage_narration

    assert _stage_narration(stage, auto_approve=auto_approve)[1] == status


# ---------------------------------------------------------------------------
# Cloning and resuming
# ---------------------------------------------------------------------------


def test_a_clone_carries_the_source_runs_settings(runner):
    """Dropping them turned an unattended run into an attended one - on the
    path recommended for recovering a run damaged by the auto-approve bug."""
    clone = runner.register_run(
        run_id="run-clone", thread_id="thread-clone",
        document_names=["brief.md"], document_paths=["/tmp/brief.md"],
        review_policy={"product_intake": False, "technical_specification": False, "sprint": False},
        reviewer="Product Manager",
        auto_approve=True,
        model_overrides={"model_name": "pinned-model"},
    )

    assert clone.auto_approve is True
    assert clone.review_policy == {"product_intake": False, "technical_specification": False, "sprint": False}
    assert clone.reviewer == "Product Manager"
    assert clone.model_overrides == {"model_name": "pinned-model"}


@pytest.mark.asyncio
async def test_a_run_with_an_inconsistent_history_refuses_to_resume(runner):
    """Two Celery tasks wrote to one graph thread; resuming reads a state no
    single run produced."""
    record = _register(runner, run_id="run-damaged")
    record.status = "failed"
    record.error = "Interrupted: this run predates the auto-approve status fix."
    runner.run_store.save(record)

    with pytest.raises(RunConflict):
        await runner.resume_run("run-damaged")

    assert runner.run_store.load("run-damaged").error.startswith("Interrupted:")


@pytest.mark.asyncio
async def test_an_ordinary_failed_run_still_resumes(runner, dispatched):
    record = _register(runner, run_id="run-ordinary")
    record.status = "failed"
    record.error = "OpenAIModelNotFoundError: the model was not found"
    runner.run_store.save(record)

    await runner.resume_run("run-ordinary")

    assert [c["run_id"] for c in dispatched] == ["run-ordinary"]


# ---------------------------------------------------------------------------
# What a failed run tells the person who has to fix it
# ---------------------------------------------------------------------------


def test_a_backend_with_no_model_loaded_is_explained_not_dumped() -> None:
    """The reader needs the instruction, not the provider's nested JSON.

    Observed live: LM Studio had unloaded its model, and the dashboard showed
    `OpenAIInvalidRequestError: Error code: 400 - {'error': {'message': 'No model
    loaded...'}}`. Nothing was wrong with the run, but finding that out meant
    reading a dict.
    """
    from app.server.runner import _explain_failure

    class OpenAIInvalidRequestError(Exception):
        pass

    message = _explain_failure(
        OpenAIInvalidRequestError(
            "Error code: 400 - {'error': {'message': 'No model loaded. Call POST "
            "/inference/load first. Or enable Model auto-switch (Settings > API) "
            "to load a requested model automatically.', 'type': 'invalid_request_error'}}"
        )
    )

    assert message.startswith("The model server would not serve the model this run asked for")
    assert "resume" in message
    # The provider's own words are kept, after the instruction.
    assert "No model loaded" in message


def test_a_loaded_but_different_model_is_explained_too() -> None:
    """Settings named one model while the server had another loaded with 'Switch
    model by request' off; "no model loaded" would have sent the reader looking
    for a problem that was not there."""
    from app.server.runner import _explain_failure

    class OpenAIModelNotFoundError(Exception):
        pass

    message = _explain_failure(
        OpenAIModelNotFoundError(
            "Error code: 404 - {'error': {'message': \"The model "
            "'unsloth/Qwen3.8-27B-GGUF' is downloaded but not loaded, and 'Switch "
            "model by request' is off, so this server can only serve the loaded model.\"}}"
        )
    )

    assert "would not serve the model this run asked for" in message
    assert "already" in message and "loaded" in message


def test_an_unreachable_backend_says_so() -> None:
    from app.server.runner import _explain_failure

    assert "could not be reached" in _explain_failure(ConnectionError("Connection refused by host"))


def test_an_unrecognised_failure_is_shown_verbatim() -> None:
    """A failure we cannot name must not be paraphrased into a guess."""
    from app.server.runner import _explain_failure

    assert _explain_failure(ValueError("structured response was empty")) == (
        "ValueError: structured response was empty")


def test_the_error_stays_short_enough_to_render() -> None:
    from app.server.runner import _explain_failure

    noisy = _explain_failure(RuntimeError("no model loaded. " + "x" * 5_000))
    plain = _explain_failure(RuntimeError("y" * 5_000))
    assert len(noisy) <= 500
    assert len(plain) <= 500
    # The instruction is what survives the cap, not the noise.
    assert noisy.startswith("The model server would not serve the model this run asked for")


def test_a_task_time_limit_says_the_run_was_still_working() -> None:
    """`SoftTimeLimitExceeded: SoftTimeLimitExceeded()` tells the reader nothing.

    Observed on one run: 54.3 minutes of healthy progress ended by a 3300-second
    ceiling, and the message named a Celery class, not a clock.
    """
    from app.server.runner import _explain_failure

    class SoftTimeLimitExceeded(Exception):
        pass

    message = _explain_failure(SoftTimeLimitExceeded())

    assert "task time limit" in message
    assert "still making progress" in message
    assert "CELERY_TASK_SOFT_TIME_LIMIT" in message


def test_the_task_time_limit_is_sized_for_a_whole_run() -> None:
    """A dispatch runs every stage of an unattended run, not one model call."""
    from app.server.tasks import celery_app

    soft = celery_app.conf.task_soft_time_limit
    hard = celery_app.conf.task_time_limit
    assert soft >= 6 * 3600, "a full local-model run does not fit in an hour"
    assert hard > soft, "the hard limit must leave room for the soft one to fire first"


# ---------------------------------------------------------------------------
# Re-running a command is not a loop
#
# `MAX_IDENTICAL_GATES` catches an agent that re-requests an identical *write*.
# Applying the same rule to a command inverts it: on one run a backend
# specialist ran `npm test`, read files, ran it again - real diagnosis between
# every run - and was stopped after five as "asking to write the same thing 5
# times in a row". It had written nothing at all.
# ---------------------------------------------------------------------------


def _approval(kind: str, path: str = "", notes: str = ""):
    return SimpleNamespace(action_kind=kind, artifact_path=path, notes=notes)


@pytest.mark.parametrize(
    ("approval", "is_a_loop"),
    [
        (_approval("write", "docs/spec.md", "Write docs/spec.md: ..."), True),
        (_approval("command", "", "Run npm test"), False),
        # Old checkpoints carry no kind; the stricter reading is the safe default.
        (_approval("unknown"), True),
        (None, True),
    ],
)
def test_only_a_repeated_write_is_a_loop(approval, is_a_loop) -> None:
    from app.server.runner import _repeat_is_a_loop

    assert _repeat_is_a_loop(approval) is is_a_loop


def test_the_approval_records_what_the_pause_would_do() -> None:
    from app.agents.approval import extract_pending_approval

    def paused(args):
        return {"__interrupt__": [SimpleNamespace(id="i1", value={"action_requests": [{"args": args}]})]}

    write = extract_pending_approval(
        paused({"relative_path": "docs/a.md", "content": "x"}), "/w", requested_by="s", stage="s",
    )
    command = extract_pending_approval(
        paused({"command": ["npm", "test"], "category": "test"}), "/w", requested_by="s", stage="s",
    )

    assert write.action_kind == "write"
    assert command.action_kind == "command"


def test_approval_signatures_distinguish_work_from_repetition():
    from app.server.runner import _approval_signature

    first = _approval_signature(_approval("write", "docs/spec.md", "# Spec"))

    assert first == _approval_signature(_approval("write", "docs/spec.md", "# Spec"))
    assert first != _approval_signature(_approval("write", "docs/plan.md", "# Spec"))
    assert first != _approval_signature(_approval("write", "docs/spec.md", "# Spec, revised"))
    assert _approval_signature(None) == ("", "")


def test_what_was_asked_for_prefers_the_half_that_says_something() -> None:
    """`The repeated request was: <unknown path>` names nothing a reader can act on."""
    from app.server.runner import _approval_signature, _what_was_asked_for

    assert _what_was_asked_for(("docs/blocker.md", "Write docs/...")) == "docs/blocker.md"
    assert _what_was_asked_for(_approval_signature(_approval("command", "<unknown path>", "Run npm test"))) == (
        "Run npm test")
    assert _what_was_asked_for(("", "")) == "an artifact write"


def test_gate_exhaustion_reports_what_the_stage_kept_doing():
    """"Raise the ceiling" was the whole message, and it is often wrong advice.

    Measured on one run: a fix stage spent all 120 approvals running `node test.js`
    against a test whose assertion could not be satisfied. A larger budget would
    have bought more non-convergence, not a fix. Identical *commands* are not a
    loop by design, so the ceiling is the right catch - it has to say what it caught.
    """
    from app.server import runner

    count = runner._GateCount()
    for n in range(runner.MAX_GATES_PER_STAGE + 1):
        verdict, signature = count.observe(SimpleNamespace(
            artifact_path="", notes="node test.js" if n % 2 else f"edit {n}", action_kind="command"))

    said = " ".join(runner._gate_failure_message("defect_fix_1_0", count, signature).split())

    assert verdict == "fail"
    assert "Its most repeated request was node test.js" in said
    assert "is not converging" in said and "a larger budget only helps the first case" in said


# ---------------------------------------------------------------------------
# What a run keeps from how it was started
# ---------------------------------------------------------------------------


async def test_a_run_keeps_the_delivery_mode_it_was_started_with(runner, dispatched, tmp_path, monkeypatch):
    """Chosen per run, not a setting beside the models: a later change of the
    deployment's default does not move a run already going."""
    from app import delivery

    monkeypatch.setenv("DELIVERY_MODE", "fast")
    _register(runner)

    await runner.start_run("run-1", document=None, repository=_repository(tmp_path), delivery_mode="thorough")

    record = runner.run_store.load("run-1")
    assert record.delivery_mode == "thorough"
    with delivery.for_the_run(record.delivery_mode):
        assert delivery.mode() == "thorough" and not delivery.fast()
    assert delivery.mode() == "fast", "outside the run, the deployment's default"


async def test_a_run_started_without_choices_takes_the_deployment_s_mode_and_the_frontier_model(
        runner, dispatched, tmp_path, monkeypatch):
    monkeypatch.setenv("DELIVERY_MODE", "fast")
    _register(runner)

    await runner.start_run("run-1", document=None, repository=_repository(tmp_path))

    record = runner.run_store.load("run-1")
    assert (record.delivery_mode, record.local_only) == ("fast", False)


async def test_a_run_started_without_the_frontier_model_keeps_every_stage_on_the_build_model(
        runner, dispatched, tmp_path):
    """Owner, 2026-10-15: a choice on the run - unchecked, all the work happens on the local model."""
    from app.models.roles import build_judgement_model, on_the_build_model_only

    _register(runner)

    await runner.start_run("run-1", document=None, repository=_repository(tmp_path), use_frontier_model=False)

    record = runner.run_store.load("run-1")
    assert record.local_only is True
    local = object()
    frontier_settings = {
        "LLM_PROVIDER": "local", "OPENAI_MODEL": "local-y", "OPENAI_BASE_URL": "http://localhost:1/v1",
        "OPENAI_API_KEY": "k", "JUDGEMENT_MODEL": "frontier-x",
    }
    assert getattr(build_judgement_model(local, frontier_settings), "model_name", None) == "frontier-x"
    with on_the_build_model_only(record.local_only):
        assert build_judgement_model(local, frontier_settings) is local


def test_the_worker_works_a_run_on_the_models_it_was_started_with():
    """Kept as a source check: driving the Celery task needs the whole worker, and
    this is the only guard that the worker applies the run's `local_only`."""
    from pathlib import Path

    source = (Path(__file__).resolve().parents[1] / "src/app/server/tasks.py").read_text()
    assert 'on_the_build_model_only(bool(getattr(record, "local_only", False)))' in source


def test_every_way_a_run_is_read_back_keeps_its_model_choice_and_its_gaps(runner):
    """A SELECT left behind when a column is added returns a record missing that field."""
    record = _register(runner, local_only=True, completion_gaps=["AC-3 ships deferred"])
    runner.run_store.save(record)

    read_back = [runner.run_store.load("run-1"), *runner.run_store.list_all(),
                 *runner.run_store.list_all(tenant_id="acme")]

    assert [(r.local_only, r.completion_gaps) for r in read_back] == [(True, ["AC-3 ships deferred"])] * 3
