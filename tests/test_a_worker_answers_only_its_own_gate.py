"""A parallel worker must not resume a sibling's paused inner thread.

Measured on one run. One `call_id` appeared three times in the transcript
under three different stage names, with three `tool_result` records microseconds
apart - `specialist_ui_ux_1` got `"status": "edited"` and the other two got
"already contains the text you asked to put there", because the first execution
had applied the edit the other two were still asking for:

    05:23:51.760  specialist_ui_ux_1    edit_artifact   W36iNNhb...
    05:23:51.765  specialist_testing_2  edit_artifact   W36iNNhb...
    05:23:51.774  specialist_ui_ux_0    edit_artifact   W36iNNhb...

Which calls were multiplied says where it came from. Every one was gated:

    write_artifact 4, replace_lines 5, edit_artifact 3, run_terminal_command 2

and every ungated call ran exactly once - read_file 50, ls 11, glob 5, grep 3,
read_command_output 7. Three models choosing the same call in the same
microsecond is not a thing; one shared field is. `pending_inner_thread_id` is a
single value, the dispatcher re-sends every task that has no output yet on a
resume, and each of those workers resumed whatever thread that field held.

`run_terminal_command` in that list is the sharp end: the shell commands ran
three times too. And because every repeat counter in this harness counts per
stage, three executions raised each counter three times - the repeated-read
tally reached 21 for what was around seven real reads, so the read refusals and
the withholding rungs fired at a third of the repetition they describe.

Nothing here is about any language or framework. It is the fan-out's own
bookkeeping.
"""

from __future__ import annotations

import pytest

from app.graph.workflow import (
    APPROVAL_PAUSE_PREFIX,
    _merge_or_reset,
    _only_this_worker_s_pause,
    _queued_pauses,
    _the_stage_that_paused,
)

#: The three stages that shared one thread, as the run named them.
OWNER = "specialist_testing_2"
OTHERS = ("specialist_ui_ux_0", "specialist_ui_ux_1")

OWNER_THREAD = "thread-48170b27:specialist_testing_2:4c718ab9"
UI_UX_0_THREAD = "thread-48170b27:specialist_ui_ux_0:11111111"


def _paused_state(**over):
    """The state as it stands when one pause has been surfaced."""
    state = {
        "stage": f"{APPROVAL_PAUSE_PREFIX}{OWNER}",
        "pending_decision": {"type": "approve"},
        "pending_inner_thread_id": OWNER_THREAD,
        "pending_approval": {"tool": "edit_artifact"},
        "specialist_pauses": {},
    }
    state.update(over)
    return state


def _as_dispatched() -> dict:
    """What reaches a worker on a parallel resume.

    `specialist_dispatch` returns `stage: specialist_dispatch_parallel` before the router fans out, so the
    `awaiting_approval:<name>` marker is gone by the time a worker runs. The first version of the ownership check read
    that marker, matched nobody, and took the decision away from its owner as well - the one run livelock.
    """
    return _paused_state(stage="specialist_dispatch_parallel", specialist_pauses={OWNER: None})


@pytest.mark.parametrize("state", [_paused_state(), _as_dispatched()], ids=["as surfaced", "as dispatched"])
def test_the_stage_whose_gate_it_is_keeps_everything(state) -> None:
    """An empty override means the worker's state is left exactly as it was, so its own resume still happens."""
    assert _only_this_worker_s_pause(state, OWNER) == {}


def test_a_stage_running_alone_owns_its_gate() -> None:
    """Linear mode: the marker and the thread come from the same pause update, so they name the same stage."""
    state = _paused_state(stage=f"{APPROVAL_PAUSE_PREFIX}test_round_0",
                          pending_inner_thread_id="thread-48170b27:test_round_0:5a5a5a5a")

    assert _only_this_worker_s_pause(state, "test_round_0") == {}


@pytest.mark.parametrize("state", [_paused_state(), _as_dispatched()], ids=["as surfaced", "as dispatched"])
@pytest.mark.parametrize("other", OTHERS)
def test_no_sibling_resumes_the_owner_s_thread_or_answers_its_call(state, other) -> None:
    """The regression itself: three workers, one thread, three executions. A sibling with no pause of its own starts
    clean, and with no gate of its own to re-surface, `stage` is left alone."""
    override = _only_this_worker_s_pause(state, other)

    assert override["pending_inner_thread_id"] is None
    assert override["pending_decision"] is None
    assert override["pending_approval"] is None
    assert "stage" not in override


def test_a_sibling_with_a_queued_pause_resumes_its_own_thread_and_declares_its_own_gate() -> None:
    """A worker whose pause is queued behind another must not lose it; declaring its gate means `_run_gated_agent`
    hands it straight back, so the pause costs no model call."""
    state = _paused_state(specialist_pauses={
        "specialist_ui_ux_0": {"pending_inner_thread_id": UI_UX_0_THREAD, "pending_approval": {"tool": "write_artifact"}},
    })

    override = _only_this_worker_s_pause(state, "specialist_ui_ux_0")

    assert override["pending_inner_thread_id"] == UI_UX_0_THREAD
    assert override["pending_decision"] is None
    assert override["stage"] == f"{APPROVAL_PAUSE_PREFIX}specialist_ui_ux_0"


def test_a_drained_pause_is_not_a_pause() -> None:
    """`None` is how a surfaced pause is marked answered."""
    override = _only_this_worker_s_pause(_paused_state(specialist_pauses={"specialist_ui_ux_0": None}),
                                         "specialist_ui_ux_0")

    assert override["pending_inner_thread_id"] is None
    assert "stage" not in override


@pytest.mark.parametrize(("state", "queued"), [
    ({"specialist_pauses": {"a": {"pending_inner_thread_id": "x"}, "b": None}}, {"a": {"pending_inner_thread_id": "x"}}),
    ({"specialist_pauses": {"a": None, "b": None}}, {}),
    ({}, {}),
    ({"specialist_pauses": None}, {}),
], ids=["drained entries dropped", "all drained", "no channel", "a channel of None"])
def test_the_queue_holds_only_pauses_not_yet_answered(state, queued) -> None:
    """Otherwise the gather node surfaces a pause that was already answered."""
    assert _queued_pauses(state) == queued


def test_draining_one_pause_leaves_the_others_queued() -> None:
    """`specialist_gather` surfaces one pause per superstep. It used to return `specialist_pauses: {}`, which
    `_merge_or_reset` reads as "start again" and which threw away the other workers' paused inner threads; they then
    reached for the single `pending_inner_thread_id` field instead."""
    queue = {
        "specialist_testing_2": {"pending_inner_thread_id": OWNER_THREAD},
        "specialist_ui_ux_0": {"pending_inner_thread_id": UI_UX_0_THREAD},
    }

    after = _merge_or_reset(queue, {"specialist_testing_2": None})

    assert _queued_pauses({"specialist_pauses": after}) == {
        "specialist_ui_ux_0": {"pending_inner_thread_id": UI_UX_0_THREAD}
    }


@pytest.mark.parametrize(("state", "stage"), [
    ({"pending_inner_thread_id": OWNER_THREAD}, OWNER),
    ({"pending_inner_thread_id": "tenant:a:b:specialist_backend_1:0123abcd"}, "specialist_backend_1"),
    ({"stage": f"{APPROVAL_PAUSE_PREFIX}test_round_0"}, "test_round_0"),
    ({"stage": "specialist_dispatch_parallel"}, None),
], ids=["from the thread id", "an outer id with colons of its own", "the marker with no thread", "nothing paused"])
def test_the_stage_that_paused_is_named(state, stage) -> None:
    assert _the_stage_that_paused(state) == stage
