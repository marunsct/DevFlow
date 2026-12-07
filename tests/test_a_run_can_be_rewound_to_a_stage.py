"""A run can be rewound to the start of any stage it started, with its files as they were, and run from there.

The owner's request: go back to a certain stage of a run and run it again
from there - after a stage made a poor decision, or after a fix to the
harness that only an earlier stage would benefit from. Every stage now
snapshots the workspace as it starts (outside every branch and tag); a rewind
makes the checkpoint before the chosen stage the run's latest and puts the
files back as that snapshot holds them.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from app.tools import version_control
from app.tools.version_control import (
    SnapshotNotTaken,
    StageSnapshot,
    commit_milestone,
    initialise_repository,
    restore_snapshot,
    snapshot_for_checkpoint,
    snapshot_workspace,
    stage_snapshots,
    workspace_snapshots,
)
from test_graph_routing import (  # noqa: F401 - `agents` is a fixture
    _approved_review,
    _document,
    _graph,
    _milestone,
    _milestone_review,
    _repository,
    _script_through_architecture,
    _security_review,
    _specialist,
    _sprint_plan,
    agents,
    responds_with,
)


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=True).stdout.strip()


def test_a_snapshot_puts_the_workspace_back_as_it_was(tmp_path):
    initialise_repository(tmp_path)
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "main.py").write_text("v1\n")
    (tmp_path / ".harness").mkdir(exist_ok=True)
    (tmp_path / ".harness" / "decisions.json").write_text("[1]")
    ref = snapshot_workspace(tmp_path, "scrum_master")
    assert ref and ref.startswith("refs/harness/stages/")
    head_then = _git(tmp_path, "rev-parse", "HEAD")

    (tmp_path / "app" / "main.py").write_text("v2\n")
    (tmp_path / "app" / "later.py").write_text("made later\n")
    (tmp_path / ".harness" / "decisions.json").write_text("[1, 2]")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "pkg.js").write_text("installed")
    commit_milestone(tmp_path, sprint=1, goal="first sprint")
    assert _git(tmp_path, "tag", "-l", "sprint-1") == "sprint-1"

    (_, stage, commit), = [s for s in workspace_snapshots(tmp_path) if s[1] == "scrum_master"]
    assert restore_snapshot(tmp_path, commit)

    assert (tmp_path / "app" / "main.py").read_text() == "v1\n"
    assert not (tmp_path / "app" / "later.py").exists()
    assert (tmp_path / ".harness" / "decisions.json").read_text() == "[1]", "the harness's own records go back too"
    assert (tmp_path / "node_modules" / "pkg.js").exists(), "installed packages are left alone"
    assert _git(tmp_path, "rev-parse", "HEAD") == head_then
    assert _git(tmp_path, "tag", "-l", "sprint-1") == "", "no sprint the rewound run has not done again"
    assert any(s[1] == "before-rewind" for s in workspace_snapshots(tmp_path)), "what it held is kept"


def test_a_workspace_that_is_not_a_repository_is_never_snapshotted(tmp_path):
    assert snapshot_workspace(tmp_path, "scrum_master") is None
    assert workspace_snapshots(tmp_path) == []


def _script(agents) -> None:
    agents.script("scrum_master", [responds_with(_sprint_plan())])
    agents.script("technical_lead", [responds_with(_milestone("backend"))])
    agents.script("specialist_backend", [responds_with(_specialist())])
    agents.script("specialist_testing", [responds_with(_specialist())])
    agents.script("milestone_reviewer", [responds_with(_milestone_review())])
    agents.script("security_reviewer", [responds_with(_security_review())])


def test_a_finished_run_is_rewound_to_a_stage_and_run_again_from_there(agents, tmp_path):
    from app.graph.workflow import rewind_points, rewind_to, start_workflow

    initialise_repository(tmp_path)
    _script_through_architecture(agents, _approved_review())
    _script(agents)
    graph = _graph()
    state = start_workflow(graph, _document(), _repository(tmp_path), "run-rewind")
    assert state["stage"] == "complete", state.get("error")

    points = rewind_points(graph, "run-rewind")
    stages = [point["stage"] for point in points]
    assert stages[0] == "product_manager" and "scrum_master" in stages
    assert not any(stage.endswith(("_worker", "_gather")) or stage == "complete" for stage in stages)
    assert len(stages) == len(set(stages)), "one point per stage entered"

    target = next(point for point in points if point["stage"] == "scrum_master")
    (tmp_path / "made_after.txt").write_text("a later stage's file")
    done = rewind_to(graph, "run-rewind", target["checkpoint_id"], str(tmp_path))

    assert {k: done[k] for k in ("stage", "files_restored")} == {"stage": "scrum_master", "files_restored": True}
    assert done["point_at"]  # where it went back to, for the KPIs (`run_kpis.live_branch`)
    assert not (tmp_path / "made_after.txt").exists()
    _script(agents)
    again = graph.invoke(None, config={"configurable": {"thread_id": "run-rewind"}, "recursion_limit": 500})
    assert again["stage"] == "complete"
    assert len(agents.requests["scrum_master"]) == 2, "the scrum master ran again"
    assert len(agents.requests["product_manager"]) == 1, "nothing before it did"


@pytest.fixture
def runner(run_store, redis_container, monkeypatch):
    from app.server.events import EventBus
    from app.server.redis_client import reset_clients
    from app.server.runner import WorkflowRunner

    reset_clients()
    monkeypatch.setenv("CHECKPOINTER_TYPE", "memory")
    return WorkflowRunner(EventBus(), run_store=run_store)


async def test_a_running_run_is_paused_before_it_is_rewound(runner):
    from app.server.runner import RunConflict

    record = runner.register_run(
        run_id="run-live", thread_id="thread-live", document_names=["brief.md"],
        document_paths=["/tmp/brief.md"], owner="alice", tenant_id="acme",
    )
    record.status = "running"
    runner.run_store.save(record)

    with pytest.raises(RunConflict, match="pause it first"):
        await runner.rewind_run("run-live", "any")


def test_a_stage_that_paused_for_approval_is_one_point(agents, tmp_path):
    """Each answered approval begins with a bookkeeping checkpoint; it is not a new entry.

    Measured on a live run: one acceptance stage answered eleven approvals and
    was listed as eleven points.
    """
    from test_graph_routing import approve_write_decision, pause_for_approval

    from app.graph.workflow import resume_pending_approval, rewind_points, start_workflow

    _script_through_architecture(agents, _approved_review())
    _script(agents)
    agents.script("scrum_master", [pause_for_approval(), pause_for_approval(), responds_with(_sprint_plan())])
    graph = _graph()
    state = start_workflow(graph, _document(), _repository(tmp_path), "run-paused")
    while str(state.get("stage", "")).startswith("awaiting_approval:"):
        state = resume_pending_approval(graph, "run-paused", approve_write_decision())

    assert state["stage"] == "complete", state.get("error")
    stages = [point["stage"] for point in rewind_points(graph, "run-paused")]
    assert stages.count("scrum_master") == 1, stages


def test_a_stage_whose_work_goes_out_side_by_side_is_one_point(agents, tmp_path, monkeypatch):
    """Measured on a live run: one sprint's dispatch, going round its paused
    workers again and again, was listed as forty-one points."""
    import dataclasses

    from test_defects_are_fixed_side_by_side import THREE
    from test_defects_are_fixed_side_by_side import _script as _script_defects
    from test_graph_routing import approve_write_decision, pause_for_approval

    from app import config
    from app.graph.workflow import resume_pending_approval, rewind_points, start_workflow

    monkeypatch.setattr("app.agents.specialists.what_the_files_already_prove", lambda *a, **k: [])
    real = config.load_settings()
    monkeypatch.setattr(config, "load_settings", lambda *a, **k: dataclasses.replace(real, execution_mode="parallel"))
    _script_defects(agents, THREE)
    agents.script("specialist_database", [pause_for_approval(), pause_for_approval(), responds_with(_specialist(tests=["t-db"]))])
    graph = _graph()
    state = start_workflow(graph, _document(), _repository(tmp_path), "run-side-by-side")
    while str(state.get("stage", "")).startswith("awaiting_approval:"):
        state = resume_pending_approval(graph, "run-side-by-side", approve_write_decision())
    assert state["stage"] == "complete", state.get("error")

    stages = [point["stage"] for point in rewind_points(graph, "run-side-by-side")]
    assert stages.count("defect_remediation") == 1, stages


def test_the_points_are_listed_one_checkpoint_at_a_time():
    """Measured on 2026-10-20: a run 11 hours long had thousands of checkpoints, and listing
    them whole got the API's workers killed for memory three times - no rewind could be made."""
    import gc
    import weakref
    from types import SimpleNamespace

    from app.graph.workflow import rewind_points

    alive: list = []
    most = [0]

    class Snapshot(SimpleNamespace):
        pass

    def history(_config):
        for n in range(200, 0, -1):
            snapshot = Snapshot(next=("test_and_triage" if n % 2 else "defect_remediation",),
                                values={"sprint_plan": object(), "current_sprint_index": 0, "big": "x" * 10_000},
                                config={"configurable": {"checkpoint_id": f"c{n}"}}, created_at=f"t{n:04d}")
            alive.append(weakref.ref(snapshot))
            gc.collect()
            most[0] = max(most[0], sum(1 for ref in alive if ref() is not None))
            yield snapshot

    points = rewind_points(SimpleNamespace(get_state_history=history), "thread")

    assert len(points) == 200 and points[0]["at"] == "t0001" and points[0]["sprint"] == 1
    assert most[0] <= 3, f"{most[0]} snapshots held at once"


def test_a_rewind_reads_its_one_checkpoint_not_the_history():
    """Measured on 2026-10-20: finding the checkpoint by scanning the history got the API's
    workers killed for memory on an 11-hour run, and the rewind could not be made."""
    from types import SimpleNamespace

    from app.graph.workflow import RewindError, rewind_to

    asked = []

    def get_state(config):
        asked.append(config["configurable"]["checkpoint_id"])
        if config["configurable"]["checkpoint_id"] != "c42":
            return SimpleNamespace(config={"configurable": {"checkpoint_id": "latest"}}, next=())
        return SimpleNamespace(config={"configurable": {"checkpoint_id": "c42"}}, next=("milestone_review",),
                               created_at="2026-10-20T07:54:42+00:00")

    def no_history(_config):
        raise AssertionError("the whole history was read")

    graph = SimpleNamespace(get_state=get_state, get_state_history=no_history,
                            update_state=lambda config, values: None)

    done = rewind_to(graph, "thread", "c42")

    assert done["stage"] == "milestone_review" and asked == ["c42"]
    with pytest.raises(RewindError):  # a checkpoint the run does not have is refused
        rewind_to(graph, "thread", "c-missing")


def test_a_rewound_stage_starts_its_own_conversation_not_one_a_note_left(tmp_path):
    """Measured on one run: the files a rewind put back held the note of a visit a deploy
    had cut off, and the rewound review carried that conversation on instead of sending
    the request built on the new code."""
    import json
    from types import SimpleNamespace

    from app.graph import abandoned_threads
    from app.graph.workflow import rewind_to

    notes = tmp_path / abandoned_threads.FILE
    notes.parent.mkdir(parents=True)
    notes.write_text(json.dumps({
        "thread|architecture_review": {"thread": "thread:architecture_review:old", "process": "gone-1"},
        "other|architecture_review": {"thread": "other:architecture_review:x", "process": "gone-2"},
    }))
    target = SimpleNamespace(config={"configurable": {"checkpoint_id": "c7"}}, next=("architecture_review",),
                             created_at="2026-10-20T22:45:51+00:00")
    graph = SimpleNamespace(get_state=lambda config: target, update_state=lambda config, values: None)

    rewind_to(graph, "thread", "c7", repo_root=str(tmp_path))

    assert list(abandoned_threads._read(tmp_path)) == ["other|architecture_review"]


def test_a_rewound_point_answers_no_gate_a_later_point_was_parked_on(tmp_path):
    from types import SimpleNamespace

    from app.graph.workflow import rewind_to

    written = []
    target = SimpleNamespace(config={"configurable": {"checkpoint_id": "c9"}}, next=("architecture_review",),
                             created_at="2026-10-20T22:45:51+00:00")
    graph = SimpleNamespace(get_state=lambda config: target,
                            update_state=lambda config, values: written.append(values))

    rewind_to(graph, "thread", "c9")

    assert written == [{"error": None, "pending_decision": None, "pending_inner_thread_id": None,
                        "pending_approval": None}]


@pytest.mark.asyncio
async def test_a_rewound_run_names_the_stage_it_went_back_to_before_it_resumes(runner, monkeypatch):
    """Still naming the gate it was paused on, the resume answered that gate on the rewound state."""
    record = runner.register_run(
        run_id="run-back", thread_id="thread-back", document_names=["brief.md"],
        document_paths=["/tmp/brief.md"], owner="alice", tenant_id="acme",
    )
    record.status = "paused"
    record.current_stage = "awaiting_approval:acceptance_author_0"
    runner.run_store.save(record)
    monkeypatch.setattr("app.graph.workflow.rewind_to",
                        lambda graph, thread, checkpoint, root=None: {"stage": "architecture_review", "files_restored": False})
    monkeypatch.setattr(runner, "_graph_for", lambda record: object())
    seen = []

    async def resume(run_id):
        seen.append(runner.run_store.load(run_id).current_stage)

    monkeypatch.setattr(runner, "resume_run", resume)

    await runner.rewind_run("run-back", "c1")

    assert seen == ["architecture_review"]


# A rewind finds the stage's own snapshot by its checkpoint and refuses a point whose snapshot was never taken.
# Deep review 2026-11-18, item D2a: a checkpoint was matched to a snapshot by the clock, and a snapshot that failed was
# logged at debug and ignored, so a stage whose snapshot failed was rewound with its files as a later stage left them.

def _a_finished_run(agents, tmp_path, thread_id: str):
    from app.graph.workflow import rewind_points, start_workflow

    initialise_repository(tmp_path)
    _script_through_architecture(agents, _approved_review())
    _script(agents)
    graph = _graph()
    state = start_workflow(graph, _document(), _repository(tmp_path), thread_id)
    assert state["stage"] == "complete", state.get("error")
    return graph, rewind_points(graph, thread_id)


def test_each_stage_snapshot_names_the_checkpoint_its_stage_started_from(agents, tmp_path):
    graph, points = _a_finished_run(agents, tmp_path, "run-named")

    named = {s.checkpoint_id: s.stage for s in stage_snapshots(tmp_path)}

    scrum = next(point for point in points if point["stage"] == "scrum_master")
    assert named[scrum["checkpoint_id"]] == "scrum_master"


def test_a_rewind_to_a_stage_whose_snapshot_failed_refuses_and_leaves_the_run_where_it_was(agents, tmp_path, monkeypatch):
    from app.graph.workflow import RewindError, rewind_to

    taking = version_control.snapshot_workspace

    def git_fails_for_the_scrum_master(root, label, *args, **kwargs):
        return None if label == "scrum_master" else taking(root, label, *args, **kwargs)

    monkeypatch.setattr(version_control, "snapshot_workspace", git_fails_for_the_scrum_master)
    graph, points = _a_finished_run(agents, tmp_path, "run-unsnapshotted")
    target = next(point for point in points if point["stage"] == "scrum_master")
    (tmp_path / "made_after.txt").write_text("a later stage's file")

    with pytest.raises(RewindError, match="not snapshotted"):
        rewind_to(graph, "run-unsnapshotted", target["checkpoint_id"], str(tmp_path))

    assert graph.get_state({"configurable": {"thread_id": "run-unsnapshotted"}}).values["stage"] == "complete"
    assert (tmp_path / "made_after.txt").exists()


@pytest.mark.parametrize("snapshots, checkpoint, since, taken", [
    ([(1_000, "early", None), (5_000, "mine", "cp-2"), (5_100, "retried", "cp-2")], "cp-2", 9_000, "mine"),
    # A checkpoint from before snapshots named their checkpoint is matched by time.
    ([(1_000, "older", None), (3_000, "its own", None), (8_000, "named later", "cp-9")], "cp-1", 2_500, "its own"),
], ids=["named by the checkpoint whatever the clock says", "from before snapshots were named"])
def test_the_snapshot_a_checkpoint_started_from_is_found(snapshots, checkpoint, since, taken):
    found = [StageSnapshot(millis, "builder", commit, named) for millis, commit, named in snapshots]

    assert snapshot_for_checkpoint(found, "builder", checkpoint, since_millis=since) == taken


def test_a_checkpoint_written_after_snapshots_named_their_checkpoint_with_none_naming_it_was_never_snapshotted():
    snapshots = [StageSnapshot(1_000, "builder", "first", "cp-1"), StageSnapshot(9_000, "builder", "a later entry", "cp-3")]

    with pytest.raises(SnapshotNotTaken):
        snapshot_for_checkpoint(snapshots, "builder", "cp-2", since_millis=5_000)
